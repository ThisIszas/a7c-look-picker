# 开机钩子（boot hook）

这里放的是**已在这台 α7C 上真实开机生效过**的钩子本体，用来让干净机身也能"装一次、永久自启"。

## 链路

```
/etc/ld.so.preload                 一行：/etc/a6400-autoexec.so
        │
        └─ /etc/a6400-autoexec.so   ← 本目录的 a6400-autoexec.so
                │  （由机身自带的 /usr/lib/libAK8975.so 改字节得来）
                └─ 开机时执行 /setting/zvc/zvc-boot.sh
                        └─ insmod zvc_fl4.ko → 装 18 档目录 → 摘旧 loader → 装本 loader
```

## 文件

| 文件 | 来源 | 大小 | sha256 |
|---|---|---|---|
| `a6400-autoexec.so` | 从实机 `/etc/a6400-autoexec.so` 原样读出（与 `/tmp/a6400-autoexec.so` 同一 inode） | 45,428 B | `f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7` |
| `ld.so.preload` | 同上，单行模板 | 23 B | — |

对照：机身原厂 `/usr/lib/libAK8975.so` 同为 45,428 B，sha256 `286e6848…`——钩子就是它的改字节副本，尺寸不变。

## 装 / 停

```bash
python tools/install_hook_fileonly.py   # 备份 → 写 .so → 写 preload → 读回校验
python tools/remove_hook_fileonly.py    # 把 preload 还原/清空 → 钩子不再加载
python tools/check_hook.py              # 只读体检：钩子在不在、会不会自启
```

## 三条硬注意事项

1. **`/etc` 与 `/tmp` 共用 `/dev/nflasha10` 同一个 inode**（实机已验证：两个路径读出的 sha256 完全相同）。**绝不要 `rm /tmp/a6400-autoexec.so`**，那会把 `/etc/a6400-autoexec.so` 一起删掉。
2. **停用请改 preload，不要删 .so**：清空 `/etc/ld.so.preload` 即可回到原厂开机行为，且可逆。
3. **写坏 `/etc` 属于普通重启救不回来**。所以安装器强制先备份到 `backups/hook/`，写入后逐字节读回比对，不一致就立即停止。

## 许可

`a6400-autoexec.so` 源自 [PCIEARIA/A6400-Extra-Menu](https://github.com/PCIEARIA/A6400-Extra-Menu)（PolyForm Noncommercial 1.0.0），经其 `tools/build_autoexec_hook.py` 从机身 `libAK8975.so` 生成。

> Required Notice: Copyright 2026 A6400 Extra-Menu contributors.

**禁止商用**，详见仓库根 `NOTICE`。
