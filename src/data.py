# -*- coding: utf-8 -*-
"""CIFAR-10 数据读取与预处理（不依赖 torchvision）。

- 从 data/cifar-10-python.tar.gz 解析官方数据（50,000 训练 + 10,000 测试）。
- 按类别分层划分训练集为 45,000 训练 + 5,000 验证（划分种子固定，保证所有实验共享同一划分）。
- 训练集增强：RandomCrop(padding=4) + RandomHorizontalFlip + CIFAR-10 归一化；
  验证/测试集仅归一化。
- 采用向量化批增强（每 epoch 由 numpy 随机生成裁剪/翻转），避免 DataLoader 多进程开销。
"""
import os
import pickle
import tarfile

import numpy as np
import torch

CIFAR_MEAN = np.array([0.4914, 0.4822, 0.4465], dtype=np.float32)
CIFAR_STD = np.array([0.2470, 0.2435, 0.2616], dtype=np.float32)
# 固定的数据划分种子：所有实验、所有模型种子共享同一份数据划分
SPLIT_SEED = 1234


def ensure_extracted(root: str) -> str:
    """确保 tar.gz 已解压，返回包含 data_batch_* 的目录。"""
    base = os.path.join(root, "cifar-10-batches-py")
    if not os.path.isdir(base):
        tgz = os.path.join(root, "cifar-10-python.tar.gz")
        assert os.path.exists(tgz), f"未找到 {tgz}，请先下载数据集"
        with tarfile.open(tgz, "r:gz") as tar:
            tar.extractall(root)
    return base


def _load_batch(path: str):
    with open(path, "rb") as f:
        d = pickle.load(f, encoding="latin1")
    x = d["data"].reshape(-1, 3, 32, 32).transpose(0, 2, 3, 1)  # -> (N,32,32,3)
    y = np.array(d["labels"], dtype=np.int64)
    return x, y


def load_cifar10(root: str):
    """返回 (train_x, train_y, test_x, test_y)，x 为 uint8 HWC。"""
    base = ensure_extracted(root)
    xs, ys = [], []
    for i in range(1, 6):
        x, y = _load_batch(os.path.join(base, f"data_batch_{i}"))
        xs.append(x)
        ys.append(y)
    train_x = np.concatenate(xs).astype(np.uint8)
    train_y = np.concatenate(ys)
    test_x, test_y = _load_batch(os.path.join(base, "test_batch"))
    test_x = test_x.astype(np.uint8)
    return train_x, train_y, test_x.astype(np.uint8), test_y


def stratified_split(y: np.ndarray, val_per_class: int = 500, seed: int = SPLIT_SEED):
    """按类别分层划分，返回 (train_idx, val_idx)。"""
    rng = np.random.RandomState(seed)
    train_idx, val_idx = [], []
    for c in np.unique(y):
        idx = np.where(y == c)[0]
        rng.shuffle(idx)
        val_idx.append(idx[:val_per_class])
        train_idx.append(idx[val_per_class:])
    return np.concatenate(train_idx), np.concatenate(val_idx)


class TrainBatcher:
    """训练集批生成器：填充至 40x40 后向量化随机裁剪/翻转，再归一化。"""

    PAD = 4

    def __init__(self, x_uint8: np.ndarray, y: np.ndarray, batch_size: int, seed: int):
        self.batch_size = batch_size
        self.y = torch.from_numpy(y.astype(np.int64))
        p = self.PAD
        n, h, w, c = x_uint8.shape
        padded = np.zeros((n, h + 2 * p, w + 2 * p, c), dtype=np.uint8)
        padded[:, p:p + h, p:p + w, :] = x_uint8
        # 以 (N, 40*40*3) 存储便于按行 gather
        self.xp = padded
        self.ph, self.pw = h + 2 * p, w + 2 * p
        self.n = n
        self.rng = np.random.RandomState(seed)
        self.mean_t = torch.from_numpy(CIFAR_MEAN).view(1, 3, 1, 1)
        self.std_t = torch.from_numpy(CIFAR_STD).view(1, 3, 1, 1)

    def __len__(self):
        return (self.n + self.batch_size - 1) // self.batch_size

    def epoch(self):
        """打乱后的批次迭代器，每个 batch 为 (x: float32 BCHW 已归一化, y)。"""
        order = self.rng.permutation(self.n)
        bs = self.batch_size
        for s in range(0, self.n, bs):
            idx = order[s:s + bs]
            yield self._make_batch(idx)

    def _make_batch(self, idx: np.ndarray):
        b = len(idx)
        p, h, w = self.PAD, 32, 32
        # 每张图随机裁剪偏移 (0..8)
        off_i = self.rng.randint(0, 2 * p + 1, size=b)
        off_j = self.rng.randint(0, 2 * p + 1, size=b)
        rows = off_i[:, None] + np.arange(h)[None, :]            # (b, 32)
        cols = off_j[:, None] + np.arange(w)[None, :]            # (b, 32)
        # 高级索引广播取裁剪块 -> (b, 32, 32, 3)
        crop = self.xp[idx[:, None, None], rows[:, :, None], cols[:, None, :], :]
        flip = self.rng.rand(b) < 0.5
        crop[flip] = crop[flip][:, :, ::-1, :]
        x = torch.from_numpy(np.ascontiguousarray(crop)).permute(0, 3, 1, 2).float()
        x = (x / 255.0 - self.mean_t) / self.std_t
        y = self.y[idx]
        return x, y


class EvalBatcher:
    """验证/测试集批生成器：仅归一化。"""

    def __init__(self, x_uint8: np.ndarray, y: np.ndarray, batch_size: int):
        x = x_uint8.astype(np.float32) / 255.0
        x = (x - CIFAR_MEAN) / CIFAR_STD
        self.x = torch.from_numpy(x).permute(0, 3, 1, 2).contiguous()
        self.y = torch.from_numpy(y.astype(np.int64))
        self.batch_size = batch_size

    def __len__(self):
        return (self.x.shape[0] + self.batch_size - 1) // self.batch_size

    def __iter__(self):
        for s in range(0, self.x.shape[0], self.batch_size):
            sl = slice(s, s + self.batch_size)
            yield self.x[sl], self.y[sl]


def load_all(data_root: str, batch_size: int, model_seed: int):
    """返回 (train_batcher, val_batcher, test_batcher)。数据划分种子固定，与模型种子无关。

    验证/测试集顺序按固定种子打乱，使固定统计批不集中于单一类别。
    """
    train_x, train_y, test_x, test_y = load_cifar10(data_root)
    tr_idx, va_idx = stratified_split(train_y)
    rng = np.random.RandomState(SPLIT_SEED + 7)
    rng.shuffle(va_idx)
    perm_t = np.random.RandomState(SPLIT_SEED + 8).permutation(len(test_y))
    test_x, test_y = test_x[perm_t], test_y[perm_t]
    train_b = TrainBatcher(train_x[tr_idx], train_y[tr_idx], batch_size, seed=model_seed)
    val_b = EvalBatcher(train_x[va_idx], train_y[va_idx], batch_size)
    test_b = EvalBatcher(test_x, test_y, batch_size)
    return train_b, val_b, test_b
