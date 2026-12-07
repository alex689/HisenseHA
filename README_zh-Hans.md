# 海信智能家居（HisenseHA）
![Hisense](hisense-electronics.png)

[English](README.md)


面向 **海信（Hisense）** 智能设备的 Home Assistant 自定义集成，使用云端 API。本 fork 在上游的储水式电热水器、空调、洗衣机、干衣机和冰箱支持基础上，增加了燃气热水器支持。



## 环境要求

- **Home Assistant** 2025.6 或更高版本（若使用更旧的核心，请查看[发行说明](https://github.com/manymuch/HisenseHA/releases)）。
- 能在官方手机 **海信爱家 App** 中正常登录的海信账号（用户名与密码一致）。
- 设备需已在 App 中完成配网，并归属到某个 **家庭**。

## 安装集成

### 方式一：HACS

[![Open your Home Assistant instance and add this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=alex689&repository=HisenseHA&category=integration)

点上面的按钮一键添加，或者手动操作：

1. 在 Home Assistant 中打开 **HACS**。
2. 进入 **集成** → 右上角菜单（⋮）→ **自定义仓库**。
3. 添加仓库 `https://github.com/alex689/HisenseHA`，类别选 **集成（Integration）**。
4. 在 **Hisense Smart Devices** 卡片中点击 **下载**。
5. 按提示 **重启** Home Assistant。

### 方式二：手动安装

1. 解压 [fork 的 main 分支压缩包](https://github.com/alex689/HisenseHA/archive/refs/heads/main.zip)，把其中的 `custom_components/hisense` 目录复制到 `config/custom_components/`。

2. **重启** Home Assistant。

## 添加设备

1. 打开 **设置** → **设备与服务** → **添加集成**。
2. 搜索 **Hisense Smart Devices**（或 **Hisense**）并选择。
3. 输入 **海信爱家 App 的用户名和密码**（若错误会提示认证失败）。
4. 选择设备所在的 **家庭**。
5. 勾选要添加的一台或多台 **设备**，完成向导。


支持中央系统室温线控器（`hitachiRoomTemperatureController`）的只读室温传感器，有昵称时沿用海信爱家中的设备名称。

## 热水器

添加集成时选择 **China (HisenseHA)**，选中热水器所在的家庭和设备。集成会创建 `water_heater` 实体。

- **储水式电热水器**沿用上游实现。上游在 ES50-C301i 上验证了开关机、当前水温、30–75 °C 设温和四种运行模式。[上游实现](https://github.com/manymuch/HisenseHA/pull/40)
  在 Home Assistant 中选择 **即时加热** 会让待机中的储水式热水器开机。设备提供 AIHome 模式定义时，集成会按机型发送模式编码。
  机型上报对应功能时，**加热胆选择**可切换单胆或双胆，**可用热水量**显示设备上报的百分比。
  **DC60-S7** 的设备页提供这两个实体。开启热水器后，即可切换**加热胆选择**。
  **DC60-S7** 支持设备端的每日预约。先设定**预约用水时间**和**预约用水温度**，确认热水器已开机，再开启**预约加热**。预约关闭时，编辑的数值保存在 Home Assistant，开启预约时一并下发。这个型号的预约用水温度与设备目标温度共用一个设定。
- **燃气热水器**按各型号的 AIHome 功能定义启用开关机和设定温度，并使用型号规定的温度范围和步长。设备上报当前水温时，实体会显示读数。请先开机，再在 Home Assistant 中调温。

燃气热水器已按海信爱家 Android 7.0.14.6 的协议和模拟云端返回验证，实际设备控制仍需真机验证。

## 欧洲 HiSmart Life 账户

添加集成时选择 **Europe (HiSmart Life / Ayla)**，使用欧洲 HiSmart Life
账户登录。默认的 **China (HisenseHA)** 选项及没有区域字段的现有配置继续
使用原来的 AIHome 流程。

欧洲后端目前仅支持 **Smart-1-110** 分体空调配置（已在 Hisense TQ35XE0CG
上确认）。不支持其他设备配置、移动空调、冰箱、洗衣机或干衣机。欧洲流程
直接选择设备，不经过 AIHome 的家庭选择步骤。

提供开关机、制冷/制热/除湿/送风/自动模式、16–32 °C 整数设定温度、室温、
七档风速、显示屏开关和手动刷新。暂不提供摆风、定时和辅助加热。欧洲设备每 5 分钟从云端读取一次状态。
欧洲账户的密码仅用于登录，不保存在配置项中；访问令牌和刷新令牌保存在
Home Assistant 的本地配置存储中。会话失效后可在欧洲专用流程中重新认证。

已验证真实账户的登录、设备及属性读取，以及 Home Assistant 配置加载。
实体控制和真实令牌续期仍需现场验证。启用自动化前，请先核对手机应用的状态，
再观察设备并测试、恢复单个设置。安装不会发送控制命令。请勿分享账户密码、
令牌或原始 HTTP 调试日志。

## 状态同步

本集成与海信 **AIHome 云端** 通信。设备状态会在初始化、实体操作后或按下「刷新状态」时读取。冰箱和热水器还会每分钟刷新一次。

每台设备在「诊断」类实体中提供一个 **刷新状态** 按钮，用于向 AIHome 云端 **请求一次当前状态**。每次按下都会产生真实的云端访问，请不要用自动化做成高频轮询。

若你需要 **实时状态**，推荐将同一台海信设备 **同时接入米家**，在 Home Assistant 里使用 [XiaomiMiot](https://github.com/al-one/hass-xiaomi-miot) 或 [XiaomiHome](https://github.com/xiaomi/ha_xiaomi_home) 订阅米家侧的状态变化，再通过 **自动化** 在小米实体变化时 **调用本集成对应设备的「刷新状态」按钮**，从而间接同步海信实体。
