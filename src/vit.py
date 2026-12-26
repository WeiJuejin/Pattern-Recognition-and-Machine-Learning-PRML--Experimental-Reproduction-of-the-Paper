# -*- coding: utf-8 -*-
"""ViT 模型定义：统一代码库，通过配置切换残差结构。

残差模式（residual_mode）：
  - "standard"  : X' = X + MSA(LN(X));  X'' = X' + MLP(LN(X'))   （α=1，即经典残差）
  - "fixed"     : X' = X + α·MSA(LN(X)); X'' = X' + α·MLP(LN(X'))，α 固定不训练
                  （alpha_fixed 为具体数值，或 "depth" 表示 α = 1/sqrt(2L)）
  - "none"      : X' = MSA(LN(X));  X'' = MLP(LN(X'))   （删除残差加法，其余结构一致）
  - "learnable" : 每层每分支独立可学习标量 α = softplus(β)，
                  β 初始化使 softplus(β0) = alpha_init（默认深度相关值 1/sqrt(2L)）；
                  learnable_branches 控制 'both' / 'attn' / 'mlp'（未学习分支固定为 alpha_init）。

所有模式共享：Patch Embedding、可学习位置编码、CLS Token、Pre-LN、分类头。
"""
import math

import torch
import torch.nn as nn
import torch.nn.functional as F


def init_beta_for(alpha_target: float) -> float:
    """求 β0 使得 softplus(β0) = alpha_target。softplus(β)=ln(1+e^β) ⇒ β0 = ln(e^a − 1) = ln(expm1(a))。"""
    return math.log(math.expm1(alpha_target))


class Attention(nn.Module):
    def __init__(self, dim: int, num_heads: int):
        super().__init__()
        assert dim % num_heads == 0
        self.num_heads = num_heads
        self.head_dim = dim // num_heads
        self.qkv = nn.Linear(dim, dim * 3)
        self.proj = nn.Linear(dim, dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        B, N, C = x.shape
        qkv = self.qkv(x).reshape(B, N, 3, self.num_heads, self.head_dim).permute(2, 0, 3, 1, 4)
        q, k, v = qkv.unbind(0)  # 各为 (B, H, N, hd)
        o = F.scaled_dot_product_attention(q, k, v)  # (B, H, N, hd)
        o = o.transpose(1, 2).reshape(B, N, C)
        return self.proj(o)


class MLP(nn.Module):
    def __init__(self, dim: int, hidden: int):
        super().__init__()
        self.fc1 = nn.Linear(dim, hidden)
        self.fc2 = nn.Linear(hidden, dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.fc2(F.gelu(self.fc1(x)))


class Block(nn.Module):
    """Pre-LN Transformer Block，支持四种残差模式。"""

    def __init__(self, dim: int, num_heads: int, mlp_hidden: int,
                 residual_mode: str = "standard",
                 alpha_fixed: float = 1.0,
                 alpha_init: float = 1.0,
                 learnable_branches: str = "both"):
        super().__init__()
        assert residual_mode in ("standard", "fixed", "none", "learnable")
        self.residual_mode = residual_mode
        self.ln1 = nn.LayerNorm(dim)
        self.attn = Attention(dim, num_heads)
        self.ln2 = nn.LayerNorm(dim)
        self.mlp = MLP(dim, mlp_hidden)

        if residual_mode == "fixed":
            self.register_buffer("alpha_const", torch.tensor(float(alpha_fixed)))
        elif residual_mode in ("standard", "none"):
            # none 模式下残差系数名义上为 1（仅用于统计记录，不加权求和）
            self.register_buffer("alpha_const", torch.tensor(1.0))
        elif residual_mode == "learnable":
            self.fixed_scale = float(alpha_init)  # 未被选择可学习的分支使用该固定值
            self.learn_attn = learnable_branches in ("both", "attn")
            self.learn_mlp = learnable_branches in ("both", "mlp")
            beta0 = init_beta_for(alpha_init)
            if self.learn_attn:
                self.beta_a = nn.Parameter(torch.tensor(float(beta0)))
            if self.learn_mlp:
                self.beta_m = nn.Parameter(torch.tensor(float(beta0)))

    # ---- 残差系数 ----
    def alpha_attn(self) -> torch.Tensor | float:
        if self.residual_mode == "learnable" and self.learn_attn:
            return F.softplus(self.beta_a)
        if self.residual_mode == "learnable":
            return self.fixed_scale
        return float(self.alpha_const)

    def alpha_mlp(self) -> torch.Tensor | float:
        if self.residual_mode == "learnable" and self.learn_mlp:
            return F.softplus(self.beta_m)
        if self.residual_mode == "learnable":
            return self.fixed_scale
        return float(self.alpha_const)

    def forward(self, x: torch.Tensor, collect: list | None = None) -> torch.Tensor:
        h = self.ln1(x)
        ya = self.attn(h)
        aa = self.alpha_attn()
        if collect is not None:
            collect.append({
                "rms_x": x.float().pow(2).mean().sqrt().item(),
                "rms_attn_raw": ya.float().pow(2).mean().sqrt().item(),
                "alpha_a": float(aa.detach()) if torch.is_tensor(aa) else float(aa),
            })
        if self.residual_mode == "none":
            x1 = ya
        else:
            x1 = x + aa * ya
            if collect is not None:
                collect[-1]["rms_attn_upd"] = (aa * ya).float().pow(2).mean().sqrt().item()

        h2 = self.ln2(x1)
        ym = self.mlp(h2)
        am = self.alpha_mlp()
        if collect is not None:
            collect[-1].update({
                "rms_x1": x1.float().pow(2).mean().sqrt().item(),
                "rms_mlp_raw": ym.float().pow(2).mean().sqrt().item(),
                "alpha_m": float(am.detach()) if torch.is_tensor(am) else float(am),
            })
        if self.residual_mode == "none":
            x2 = ym
        else:
            x2 = x1 + am * ym
            if collect is not None:
                collect[-1]["rms_mlp_upd"] = (am * ym).float().pow(2).mean().sqrt().item()
        return x2


class ViT(nn.Module):
    """轻量 ViT：Patch=4, CLS Token, 可学习位置编码, Pre-LN, Linear 分类头。"""

    def __init__(self, img_size: int = 32, patch_size: int = 4, in_ch: int = 3,
                 num_classes: int = 10, dim: int = 128, depth: int = 8,
                 num_heads: int = 4, mlp_hidden: int = 512,
                 residual_mode: str = "standard", alpha_fixed: float = 1.0,
                 learnable_branches: str = "both", alpha_init_mode: str = "depth"):
        super().__init__()
        self.depth = depth
        self.residual_mode = residual_mode
        num_patches = (img_size // patch_size) ** 2
        self.patch_embed = nn.Conv2d(in_ch, dim, kernel_size=patch_size, stride=patch_size)
        self.cls_token = nn.Parameter(torch.zeros(1, 1, dim))
        self.pos_embed = nn.Parameter(torch.zeros(1, num_patches + 1, dim))

        # 可学习模式的初始化值：默认深度相关 1/sqrt(2L)
        if alpha_init_mode == "depth":
            alpha_init = 1.0 / math.sqrt(2.0 * depth)
        else:
            alpha_init = float(alpha_fixed)

        self.blocks = nn.ModuleList([
            Block(dim, num_heads, mlp_hidden,
                  residual_mode=residual_mode,
                  alpha_fixed=(1.0 / math.sqrt(2.0 * depth)) if (alpha_fixed == "depth") else alpha_fixed,
                  alpha_init=alpha_init,
                  learnable_branches=learnable_branches)
            for _ in range(depth)
        ])
        self.ln_f = nn.LayerNorm(dim)
        self.head = nn.Linear(dim, num_classes)
        self._init_weights()

    def _init_weights(self):
        nn.init.trunc_normal_(self.pos_embed, std=0.02)
        nn.init.trunc_normal_(self.cls_token, std=0.02)
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.trunc_normal_(m.weight, std=0.02)
                if m.bias is not None:
                    nn.init.zeros_(m.bias)
            elif isinstance(m, nn.LayerNorm):
                nn.init.ones_(m.weight)
                nn.init.zeros_(m.bias)

    def forward(self, x: torch.Tensor, collect: list | None = None) -> torch.Tensor:
        B = x.shape[0]
        x = self.patch_embed(x).flatten(2).transpose(1, 2)      # (B, N, C)
        x = torch.cat([self.cls_token.expand(B, -1, -1), x], dim=1)
        x = x + self.pos_embed
        for blk in self.blocks:
            x = blk(x, collect=collect)
        x = self.ln_f(x)
        return self.head(x[:, 0])

    # ---- 辅助接口 ----
    def alphas(self) -> list[dict]:
        """返回每层 Attention / MLP 分支的当前残差系数。"""
        out = []
        for blk in self.blocks:
            aa, am = blk.alpha_attn(), blk.alpha_mlp()
            out.append({
                "alpha_a": float(aa.detach()) if torch.is_tensor(aa) else float(aa),
                "alpha_m": float(am.detach()) if torch.is_tensor(am) else float(am),
            })
        return out

    def param_groups(self, weight_decay: float) -> list[dict]:
        """权重衰减分组：可学习残差系数（以及 bias/LN 权重）不做 weight decay。"""
        decay, no_decay = [], []
        for name, p in self.named_parameters():
            if not p.requires_grad:
                continue
            if "beta_" in name or p.ndim < 2:
                no_decay.append(p)
            else:
                decay.append(p)
        return [
            {"params": decay, "weight_decay": weight_decay},
            {"params": no_decay, "weight_decay": 0.0},
        ]

    def branch_parameters(self, layer: int, branch: str) -> nn.Parameter:
        blk = self.blocks[layer]
        return blk.beta_a if branch == "attn" else blk.beta_m


def build_model(cfg: dict) -> ViT:
    return ViT(
        img_size=cfg["img_size"], patch_size=cfg["patch_size"], num_classes=cfg["num_classes"],
        dim=cfg["dim"], depth=cfg["depth"], num_heads=cfg["num_heads"], mlp_hidden=cfg["mlp_hidden"],
        residual_mode=cfg["residual_mode"],
        alpha_fixed=cfg.get("alpha_fixed", 1.0),
        learnable_branches=cfg.get("learnable_branches", "both"),
        alpha_init_mode=cfg.get("alpha_init_mode", "depth"),
    )
