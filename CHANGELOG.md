# CHANGELOG

## v2.0 — 2026-12-01（已实机验证，发布版）

浮层完成版：分页、通栏按键、原始档名、全简体文案。实机四轮迭代后定版。

**变更**

- **分页**：每页 7 行、共 3 页（19 项＝18 档 + 关闭）；`look_menu_top()` 按页对齐，`look_menu_page_count()` 返回 3。
- **翻页键**：初版为左右并排（`prev 4..76` / `next 76..148`, `y 364..400`），实测「上一页」不可点——日志显示按压坐标 `x≈85–112, y≈347–353` 全落在右半边。改为**左栏通栏上下堆叠**：`上一页 y 302–344`、`下一页 y 348–390`，命中判定只看 y（`y >= BTN_NEXT_Y0-2` → 下一页，等），横向任意位置均可。
- **离开键**：左栏底部通栏 `y 396–474`，颜色用选中态，点击调 `look_menu_close()`；MENU 长按仍可退出。
- **档名改原始标识**：`ST 标准` / `PT 人像` / `NT 中性` / `FL 胶片` / `FL2` / `FL3` / `IN 即刻` / `SH 高调` / `ClassicChrome` / `ClassicNeg` / `NostalgicNeg` / `Astia` / `Velvia` / `ProNegHi` / `ProNegStd` / `Provia` / `GR_Positive` / `GR_Negative`（与 `docs/04-kernel-protocol.md` 槽位表一一对应）。
- **排版**：标题「创意 LOOK」左对齐上移（`y 8`）、橙色短横压其下（`y 40`）、分割线 `y 76`、档名 `y 50`；底栏三条提示改为等距三块（`x 172 / 302 / 448`）。
- **文案全简体**（此前混有繁体）。
- **触摸日志**保留：`/setting/zvc/look-touch.log`，每行 `s= x= y= v= t= b= p=`，上限 240 行——正是靠它定位了翻页键错位。

**修掉的三个实测 bug**

1. `touch_ready` 永不置位（v1.2/v1.2b 把抬起无条件置位包进了 `if (touching)`）→ 所有点按被 `if (!m->touch_ready) return 0;` 丢弃，表现为「无法选中，无法触摸」。
2. 翻页键热区与实际按压坐标错位（见上）。
3. 底栏文字挤压、标题层级颠倒。

**产物**

- `build/a7c-look-ui2.so` 9,364 B，sha256 `d3e047ef44203a19d83d5b2a3ca2f48e048a20e136ef587efdd5d94ccfa11d93`，md5 `8cfa59b3430629c65e2c95a7e05c3540`（机上读回一致）。
- `dist/` 同步为 2.0 产物；`payload.bin` / `a7c-look-guard.elf` 与 1.x 逐字节不变（loader 未改）。

**实机验证（2026-12-01）**

- 部署：`tools/deploy_fileonly.py`（FileControl 直写 + md5 读回）。每次换件后须**拔 USB、拔电池 10 s 冷启动**；开机先**半按快门**激活触摸屏，再长按 MENU 2 s。
- 结果：三键全部可点、翻页正确、离开即关浮层、档名与底栏排版符合设计。

**未做**

- 转盘/方向键导航：键码未取（`InfraInput::GetPhyKeyStatus` 可做打点版探测）。
- 标题仍为白色（`GEN_Label` 颜色属性 id 未确认）。
- 滑动翻页（拖动条）：需要拖动中不下发 `lay_slot`，留待 3.0 一并处理。

**文档补充（同日）**

- 新增「开机后请等 30 秒 – 1 分钟」章节：冷启动后约 37 s 才换 loader、装载浮层，这段时间按 MENU / 戳屏幕容易整机冻死；固定节奏改为「等够 → 半按快门 → 轻触一次 → 长按 MENU」。
- 效果样张回归：`docs/images/demo-family.jpg`（18 档全家福）、`demo-cat-nc.jpg`（用 NC/ClassicNeg 拍的猫）、`demo-incamera.jpg`（v1.0 旧版卡片界面，仅存档），来源为原 README 的 GitHub 附件。

**开机钩子入库（同日，修复 A7C-000）**

- 仓库原本只替换 `/setting/zvc/zvc-boot.sh`，**不自带开机钩子**；干净机身装完重启即失效（另一位用户实测踩到）。链路：`/etc/ld.so.preload` → `/etc/a6400-autoexec.so`（上游 A6400 Extra-Menu 由 `libAK8975.so` 改出）→ 开机执行 `zvc-boot.sh`。
- 实机读出并入库：`boot/hook/a6400-autoexec.so`（45,428 B，sha256 `f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7`）、`boot/hook/ld.so.preload`、`boot/hook/README.md`。
- 新增工具：`tools/install_hook_fileonly.py`（备份 → 写 `.so` → 写/追加 preload → 逐字节读回校验，不一致即停）、`tools/remove_hook_fileonly.py`（清空/还原 preload，可逆）、`tools/check_hook.py`（只读体检）、`tools/probe_hook.py`（抓钩子当模板）。
- `install.py` 增加 `check_boot_hook()` 前置检查；README 增「开机钩子：仓库自带，装一次永久生效」与「1b. 装开机钩子」步骤。
- 实机验证：写 `.so`、写 `.preload` 两条路径读回一致；拔电池冷启动后浮层正常唤出。证据见 `docs/evidence/hook-probe-20261201.log`、`docs/evidence/hook-install-20261201.log`。
- 硬注意事项：`/etc` 与 `/tmp` 共用 `/dev/nflasha10` 同一 inode（`/etc/a6400-autoexec.so` ≡ `/tmp/a6400-autoexec.so`），**切勿 `rm /tmp/a6400-autoexec.so`**；停用请清空 preload。

## v1.1 — 2026-11-30（已实机验证）

把浮层从「4×5 卡片」改成对标机身「创意风格」页的竖条布局，让右侧整片留空给实时取景。

**变更**

- `src/look_ui.c`：`draw()` 重排——只绘制左侧 152 px 竖条 + 右侧细分割线 + 底部提示条，**不再铺全屏底**（原先是 alpha 148 的全屏矩形），右侧 488 px 一像素不画，取景原样透出。
- 档位由「4 页 × 5 行」改为「单条可滚动竖条」：`look_menu_top()` 让窗口跟随当前选中项（9 行窗口，共 19 项＝18 档 + 關閉）。
- 屏上文字改「創意 LOOK」标题 + 橙色短横 + 当前档名；底栏三条提示。
- 触控由「按行号」改为按线性档位（`look_menu_index_at` / `look_menu_pick`），支持在竖条内拖动跟随。

**产物**

- `build/a7c-look-ui2.so` 9,308 B，sha256 `0898523d056a3f4b…`，md5 `2701e6b672e014751657bfa240598bd4`；`payload.bin` / `a7c-look-guard.elf` 与 v1.0 逐字节不变（loader 未改）。
- 版式预览：`docs/images/look-page-2.0-mock.png`，渲染脚本 `tools/mock_look_page.py`。

**实机验证（2026-11-30 晚）**

- 部署方式：`tools/deploy_fileonly.py` —— 认证后用 `FileControl 0xff01` 直读直写，**不依赖服务终端**。机上旧件先读回存 `backups/a7c-look-ui2.so.v10-from-body`（9,304 B，md5 `ad81946e…`），再写新件并读回比对（MATCH）。回滚用 `tools/restore_fileonly.py`。
- 生效条件：必须**拔电池 10 s** 真正断电重启。仅拨电源开关 OFF/ON 时 SoC 未复位（插着 USB 更不会断电），`/tmp_bt/a7c-look-ui2.so` 仍是上一份旧副本，长按 MENU 唤起的就是旧界面。断电重启后 boot 脚本才重新 `cp`，界面即更新。
- 结果：左侧竖条 8 行可见、选中行橙色标条、右侧取景实时透出、顶部「創意 LOOK」+ 两位档号档名、底栏三提示，与设计一致。

**未做**

- 方向键/转盘导航：α7C 的 dpad 事件码尚未取得（`viewUnified2.so` 菜单代码里不出现键码，键处理在公共输入层），需要真机探测后再接。
- 标题文字仍为白色：`GEN_Label` 的颜色属性 id 未确认，橙色只体现在短横与选中条上。

## v0.1.2 — 2026-11-30

把全项目的已知问题收成一本台账。

**新增**

- `ISSUES.md`：23 条，分 P0 阻断（A7C-001~008）/ P1 设计限制（010~014）/ P2 工程维护（020~026）/ P3 授权（030~031），另留 CLOSED 段记录已证伪的原生菜单路线（040）。每条含现象、成因、处置与状态（`OPEN` / `UNVERIFIED` / `DESIGN` / `CLOSED`）。附「提新 issue 的最小信息」四项。
- README 增「已知问题」段，指向该台账。

**变更**

- 明确记录 `install.py` 状态为 `UNVERIFIED`：只做过 `--dry-run` 与判据核对，尚未实机端到端跑过。

## v0.1.1 — 2026-11-30

让「下载仓库 → 一条命令装完」成立：把此前刻意排除的安装件全部收进仓库。

**新增**

- `vendor/`：`zvc_fl4.ko`（α7C 成像侧内核模块，移植自 dino2048，MIT）、`zvc_all_sel1.elf`（18 档曲线加载器）、`a7c-look-guard.elf`（RAM loader 注入器，与 A6400 Extra-Menu 发布包逐字节相同）、`vendor/README.md`（来源、授权、哈希）。
- `install.py`：一键安装。传 8 个文件 → `check` 只读自检（`code_bytes=416` + 三个硬编码地址）→ `install`（`hook_readback=1`）→ 备份原厂脚本并挂自启。任一判据不符即中止。支持 `--dry-run` / `--status` / `--no-autostart`。
- `.gitignore`（此前线上仓库缺此文件）。

**变更**

- `NOTICE`：改写上游二、上游一的措辞——原本写「本倉庫不含該模組」，现明确 `vendor/zvc_fl4.ko` 即为该移植件、依 MIT 转授；guard 注明随 `vendor/` 分发且未修改。
- `README`：安装段从「三件事」改为一条命令，补三层结构表与完整性校验；`发到 GitHub` 段替换为「校验下载完整性」。
- `docs/02`、`docs/03`：产物位置由「去上游拿」改为本仓库 `vendor/`，并补一键安装入口。

## v0.1.0 — 2026-11-29

首个可用版本，ILCE-7C / FW 2.00 实机验证。

**新增**

- 原生浮层 LOOK 选择器：长按 MENU 2000 ms 唤出，4 页 × 5 行共 18 档，末页带「關閉 Look（回原廠）」。
- 底部三颗按钮：`Look 開/關`、`關閉`（只关浮层）、`下頁`。
- 点行 → `svc #0` 直接下发 `FD_APPLY(0x7E5D)`，`r1 = NEUTRAL`、`r2 = 槽号`，即时生效。
- 心跳用 Sony 原生 `onAnimate`（vtable[34]），15 ms 限速。
- 开机自启脚本：等 film runtime `phase=daemon` → 用它的 payload 摘掉它的 loader → 装我们的。
- `tools/a7c_lookctl.py`：status / upload / check / install / remove / dbg / pull / shell。
- `dist/`：本版可部署产物 + sha256，与仓库源码构建结果逐字节一致（已验证复现）。

**已知问题**

- 换 `.so` 必须冷启动；同路径二次 `dlopen` 不重载。
- 开机后必须轻触屏幕一次，模块才会挂载（payload 只挂在 `dlopen` 桩上）。
- 开机交换阶段有低概率把整机 UI 冻住（`remove` 的 resume 耗时 12 ms–74 s 波动）。实测出现过 1 次，断电恢复。
- 插着 USB（service mode）看不到颜色变化，必须拔线。
- 无救砖通道。

**走过的死路（不进仓库，只留结论）**

- `viewUnified2.so` 原生菜单 v14 → v21 共 21 版：插行、换 `st_value`、改索引、改 `.uxc` 字符串标签，全部无效果；且菜单页不显示实时取景，方向本身不成立。
- 第一版 `FD_APPLY` 用 `syscall(SYS_write, 0x7E5D, &req, 12)` 指针传参，被内核静默丢弃（`-22`），画面不动。
