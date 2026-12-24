# enecess Home Assistant 集成

[English](README.md) • [Deutsch](README.de.md) • [Français](README.fr.md) • [Polski](README.pl.md) • [Italiano](README.it.md)

本仓库提供 **enecess** 品牌产品的 Home Assistant（简称 HA）自定义集成。

> **Home Assistant 版本要求：2025.12.5 或更高版本。**

## 当前支持的设备

- **ecoMain**：支持本地 Modbus TCP（自动发现或手动添加）和 enecess 云端连接。
- **ecoSolarMonitor** 仅支持本地连接，请从所属 ecoMain 的子设备列表中添加。可在[可优化功率](#solar-power)示例中对比理论功率、校准功率和实际功率。
- **ecoPlug**：仅支持 enecess 云端。同一账号可选择多个插座，添加后可在**配置**中调整。

ecoMain 本地功能与固件版本：

- **136–138**：有功功率、正向/反向有功电能。
- **139 及以上**：增加九类测量，可在**通道配置**中设置相位。
- **140 及以上**：可设置分路电流互感器，支持 ecoSolarMonitor 及其光伏设置。

低于 136 的固件不支持本地连接，请使用官方工具更新。ecoSub 或 ecoSolarMonitor 离线时，其传感器显示不可用，其他设备继续更新；原有选择会保留。更新固件后，请重新加载集成。

---

## 安装集成

**Home Assistant 2026.11 或更高版本：** 在 **Settings → Marketplace → Browse** 中找到 **enecess**，选择 **Install**，并按提示重启（[官方指南](https://www.home-assistant.io/integrations/marketplace/)）。

> ![Home Assistant Marketplace: enecess under Available on the Browse tab](docs/images/ha-marketplace-search.jpg)

**Home Assistant 2026.10 或更早版本：** 本集成已收录到 **HACS 默认仓库列表**，可直接在 HACS 中搜索 **enecess** 安装。

### 1）安装 HACS（如果你还没有安装）

请先参考 HACS 官方文档完成安装和基础配置：

- **开始使用 HACS**
  [👉点击前往](https://hacs.xyz/docs/use/)

### 2）在 HACS 中下载 / 安装集成

1. 在 Home Assistant 中打开 **HACS**。
2. 搜索 **enecess**，并打开集成详情。
3. 点击 **Download** 下载。
4. 下载完成后，**重启 Home Assistant**：
   - 设置 → 系统 → 重启

> ![HACS: Search for the enecess integration](docs/images/hacs-integration-download-1.png)

---

> ![Home Assistant: Restart Home Assistant in the System menu](docs/images/ha-restart.jpg)

---

## 在 Home Assistant 中添加集成

页面中的**操作**提供**下一步**、**保存**、**返回上一步**或**取消**。选择操作后提交表单；在菜单中用**下一步操作**选择功能，最后选择**完成**保存配置。

ecoMain 的配置流程有 **两种入口**：

### 方式一：从“已发现”入口（zeroconf / mDNS 自动发现）

本集成支持 **zeroconf（mDNS）扫描**。
当 ecoMain 上电并与 Home Assistant 处于同一网络时：

1. 进入 **设置 → 设备与服务**。
2. 在页面上部的 **已发现（Discovered）** 区域，应该能看到 **enecess / ecoMain** 设备卡片。
3. 点击该卡片上的 **添加（Add）**。
4. 在**确认设备**页面核对自动发现的序列号和 IP 地址，点击**提交**。
5. 按[本地添加流程的第 3 至 5 步](#local-setup)继续设置。

> ![Home Assistant: Open Devices & services](docs/images/ha-add-integration-1.jpg)

---

> ![Home Assistant: Discovered ecoMain card with Add](docs/images/ecomain-solar-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and IP address from the Discovered card](docs/images/ecomain-solar-local-confirm.jpg)

### 方式二：从“添加集成”入口（手动启动）

1. 进入 **设置 → 设备与服务（Devices & services）**。
2. 点击 **添加集成（Add Integration）**。
3. 搜索 **enecess**。如果 Home Assistant 列出了已发现的设备，选择 **Set up another instance of enecess** 即可自行选择设备类型。
4. 选择设备类型：
   - **ecoMain**：继续选择**自动发现（本地）**、**手动设置（本地）**或**账号登录（云端）**。
   - **ecoPlug**：直接进入云端账号登录。

> ![Home Assistant: Search for enecess in Add Integration](docs/images/ha-add-integration-2.jpg)

---

> ![Home Assistant: Set up another instance of enecess](docs/images/ha-add-integration-3.jpg)

---

> ![enecess: Add Device with ecoMain selected](docs/images/select-device-type.jpg)

---

> ![ecoMain: Choose the local or cloud Add Method](docs/images/select-add-method.jpg)

---

## ecoMain 支持的添加方式与详细流程

ecoMain 目前支持三种添加方式：

1. **自动发现（本地）**
   - 入口：
     - “添加集成” → enecess → ecoMain → 选择：*自动发现（本地）*
     - 或从设备与服务页面点击 **已发现的 ecoMain 卡片**
2. **手动设置（本地）**
3. **账号登录（云端）**

---

<a id="local-setup"></a>

### A）自动发现（本地）

适用于 ecoMain 与 Home Assistant 处于同一局域网，且网络允许 mDNS 发现的情况。

1. 从 **添加集成 → enecess → ecoMain → 自动发现（本地）** 开始，或点击已发现 ecoMain 卡片上的**添加**。
2. 如出现设备列表，按序列号和 IP 地址或主机名选择 ecoMain，再确认设备信息。
3. 在**设备设置**中选择要添加的在线 ecoSub 或 **ecoSolarMonitor**。在 **Modbus 轮询间隔**中选择 **1、5、10、30 或 60 秒**（默认 **5 秒**），然后选择**下一步**。没有在线子设备时也可设置间隔。
4. 在**测量类型**中，分别从 **ecoSolarMonitor**（已选择时显示）和 **ecoMain / ecoSub** 选择测量类型，再选择**保存**。
5. 按需配置**额外实体**，例如对有功功率取反或取绝对值，也可以对多个源实体求和或求平均值。最后选择**完成**。

排错提示：

- 如扫描不到设备，可尝试改用 **手动设置（本地）**。
- 请确保 Home Assistant 与 ecoMain 处于同一网段 / VLAN。
- 部分路由器会隔离多播 / mDNS，需要在路由器中开启相关功能。

> ![ecoMain: Automatic Discovery with a discovered device selected](docs/images/ecomain-select-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and address after discovery or manual entry](docs/images/ecomain-local-confirm.jpg)

---

> ![Initial setup with ecoSub 1 and ecoSolarMonitor selected and a five-second polling interval](docs/images/ecomain-device-setup.jpg)

---

> ![ecoMain: Measurement Types with five ecoSolarMonitor measurement types selected by default](docs/images/ecomain-solar-measurements.jpg)

---

> ![ecoMain: Measurement Types with nine optional ecoSolarMonitor measurement types and a separate meter group](docs/images/ecomain-solar-measurements-daily.jpg)

---

> ![ecoMain: Extra Entities with Finish selected](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign ecoMain, ecoSub and ecoSolarMonitor to areas](docs/images/ecomain-solar-assign.jpg)

---

### B）手动设置（本地）

自动发现失败时可使用此方式。请先从路由器或设备设置中查到 ecoMain 的 **IP / 主机名**，并准备好标签上的**主机序列号**。

步骤：

1. 选择 **ecoMain → 手动设置（本地）**。
2. 输入**主机序列号**和**地址（IP 或主机名）**，确认设备信息。
3. 按[本地添加流程的第 3 至 5 步](#local-setup)选择子设备、轮询间隔和测量类型，按需配置额外实体。

排错提示：

- 确认 Home Assistant 能访问到该 IP（同一局域网、无防火墙阻断）。
- Modbus TCP 使用端口 **502**，无需在界面中填写。
- 如果无法连接，请重新确认 IP / 主机名、网线连接及网络权限。

> ![ecoMain: Select Manual Setup (Local)](docs/images/ecomain-manual-input-1.jpg)

---

> ![ecoMain: Manual Setup with serial number and address fields](docs/images/ecomain-manual-input-2.jpg)

---

### C）账号登录（云端）

在以下情况使用：

- 希望通过 **enecess 云平台** 读取 ecoMain 数据。
- 你的 ecoMain 已经绑定在 **enecess App 账号**（手机 App）下。

> **重要说明：**
> 这里的云端登录使用的是你在 **enecess 官方 App（Android / iOS）** 上使用的账号和密码。
> 本集成不会为你创建新的账号，请直接使用你在 App 中登录的同一套账户信息。

步骤：

1. 选择 **ecoMain → 账号登录（云端）**，输入 enecess App 的**用户名**和**密码**。
2. 在 **ecoMain 主机**下拉列表中选择设备，再在下一页勾选需要添加的 ecoSub。
3. 选好**测量类型**后选择**保存**。按需配置**额外实体**，最后选择**完成**。

云端数据约每 **60 秒**更新。本地 Modbus 的默认轮询间隔为 **5 秒**。

> ![ecoMain: Select Account Login (Cloud)](docs/images/ecomain-cloud-login-1.jpg)

---

> ![ecoMain: Account Login with username and password fields](docs/images/ecomain-cloud-login-2.jpg)

---

> ![ecoMain: Select a device from the ecoMain Master dropdown](docs/images/ecomain-cloud-master-select.jpg)

---

> ![ecoMain: Confirm Device with cloud ecoSub selection](docs/images/ecomain-cloud-slaves-select.jpg)

---

> ![ecoMain: Measurement Types with cloud active energy and power selected](docs/images/ecomain-measurement-types-cloud.jpg)

---

> ![ecoMain: Cloud Extra Entities menu with Finish selected](docs/images/ecomain-cloud-extra-entities.jpg)

---

> ![Home Assistant: Name and assign cloud ecoMain and ecoSub to areas](docs/images/ecomain-cloud-accomplish.jpg)

---

## ecoPlug 云端添加流程与实体行为

ecoPlug **仅支持通过 enecess Cloud 添加**。本集成不提供 ecoPlug 本地添加方式，也不为 ecoPlug 提供额外实体配置。

添加步骤：

1. 进入 **设置 → 设备与服务 → 添加集成**，选择 **enecess**。
2. 设备类型选择 **ecoPlug**。
3. 输入 enecess App 云端账号的用户名和密码。
4. 登录成功后，从列表中**多选一个或多个**插座；每个选项都会显示插座名称和序列号。
5. 选择**保存**，点击**提交**。Home Assistant 会为该账号创建一个 ecoPlug 集成条目，包含所有选中的插座。
6. 后续如需更改选择，进入 **设置 → 设备与服务 → enecess → 配置**，在**选择要保留的插座**中勾选至少一个插座并保存。

> ![enecess: Add Device with ecoPlug selected](docs/images/ecoplug-select-device-type.jpg)

---

> ![ecoPlug: Account Login with username and password fields](docs/images/ecoplug-cloud-login.jpg)

---

> ![ecoPlug: Choose plugs to add and submit with Save selected](docs/images/ecoplug-select.jpg)

---

> ![Home Assistant: Name and assign ecoPlug to an area](docs/images/ecoplug-complete.jpg)

---

> ![ecoPlug: Open configuration from the integration entry](docs/images/ecoplug-options.jpg)

---

> ![ecoPlug: Adjust the plugs to keep in this entry](docs/images/ecoplug-selection-options.jpg)

每个已选择的 ecoPlug 只创建以下实体：

- 一个用于通过云端开关插座的**开关实体**。
- `power_rt`：一个以 **W（瓦）**为单位的有功功率传感器。
- `energy_total`：一个以 **kWh（千瓦时）**为单位的累计有功电能传感器。

ecoPlug 数据约每 **60 秒**更新。开关操作成功后会立即显示目标状态，后续以云端更新的状态为准。

> ![ecoPlug: Switch, cumulative energy in kWh and active power in W](docs/images/ecoplug-entities.jpg)

---

## 配置与调整

### 修改已添加的集成条目

进入 **设置 → 设备与服务 → enecess**，点击对应条目旁的**配置**齿轮图标。

> ![Home Assistant: Configure gear next to the local ecoMain entry](docs/images/ecomain-integration-entry.jpg)

- ecoMain 可调整已选择的 ecoSub/ecoSolarMonitor、测量类型、额外实体和本地安装设置。
- 在本地 ecoMain 条目的**设备设置 → Modbus 轮询间隔**中选择 **1、5、10、30 或 60 秒**。表单预选已保存的间隔，未设置时默认为 **5 秒**。在**下一步操作**中选择**完成**，提交后应用更改。
- ecoPlug 可调整已选择的插座。
- 设备类型、添加方式和 ecoMain 主设备不能直接更改；如需更换，请移除条目后重新添加。

为已有本地条目添加或调整 ecoSolarMonitor 测量类型：

1. 在**设备设置 → 选择要添加的从机**中选择 **ecoSolarMonitor** 及需要的 ecoSub，进入**测量类型**。
2. 分别选择 **ecoSolarMonitor** 和 **ecoMain / ecoSub** 的测量类型，选择**保存**。
3. 按需进入**通道配置**或 **ecoSolarMonitor 配置**；返回菜单后选择**完成**。

> ![Modbus polling interval options in seconds](docs/images/ecomain-polling-interval.jpg)

### 测量类型

添加设备后选择测量类型；后续可在**配置 → 下一步操作 → 测量类型**中修改。

- **ecoSolarMonitor** 和 **ecoMain / ecoSub** 的测量类型分别选择，两组合计至少保留一项；支持只选择 ecoSolarMonitor 的测量类型。
- 选择**保存**后，最后在菜单选择**完成**。
- 取消设备或测量前，请先移除依赖它们的额外实体。
- 取消勾选 ecoSolarMonitor、理论功率或实际功率前，请先将[可优化功率](#solar-power)的计算方式设为**关闭**并保存。
- 仅当本地 ecoMain 的固件版本低于 139 时，此页面才会显示固件升级提示。

以下列出 ecoMain / ecoSub 的本地测量类型；ecoSolarMonitor 的测量类型见 [ecoSolarMonitor](#solar-entities)。

| 测量类型   | 含义                    | 默认选择 |
| ------ | --------------------- | ---- |
| 正向有功电能 | 沿 CT 箭头方向累计的有功电能（Wh）  | 是    |
| 反向有功电能 | 逆 CT 箭头方向累计的有功电能（Wh）  | 是    |
| 正向无功电能 | 正向累计无功电能（varh）        | 否    |
| 反向无功电能 | 反向累计无功电能（varh）        | 否    |
| 视在电能   | 视在电能 (VAh)            | 否    |
| 有功功率   | 实时有功功率（W）             | 是    |
| 无功功率   | 无功功率（var）             | 否    |
| 视在功率   | 视在功率（VA）              | 否    |
| 电压     | 电压（V）                 | 否    |
| 电流     | 电流（A）                 | 否    |
| 功率因数   | 有功功率与视在功率之比，无单位       | 否    |
| 频率     | 电网频率（Hz），仅 ecoMain 提供 | 否    |

各测量类型适用的相位、合计和通道见下文实体表。云端仅提供**有功功率**和**有功电能（累计及每分钟增量）**，默认均选中。ecoPlug 固定提供开关、有功功率和累计有功电能实体。

<a id="solar-power"></a>

### ecoSolarMonitor 可优化功率

可优化功率表示实际功率比基准值低多少瓦。此功能默认**关闭**，仅适用于固件 **140 及以上**、已选择 **ecoSolarMonitor** 的本地 ecoMain。

- **直接计算**以理论功率为基准。
- **自动校准**根据 Home Assistant Recorder 中的理论功率和实际功率历史数据修正理论功率，以校准功率为基准。

计算时，负的实际功率按 0 W 处理。实际功率达到或超过基准值时，可优化功率为 0 W。

下图为 Home Assistant 仪表盘示例，使用**模拟数据**。13:00 时，实际功率为 4,200 W，按理论功率 6,000 W 直接计算，可优化功率为 **1,800 W**。校准后，基准值降至 5,400 W，绿线末端的可优化功率为 **1,200 W**。10:00 左右，校准功率继续上升，实际功率短暂下降，两者的差距在绿线上形成明显的峰值。

> ![Home Assistant dashboard with simulated data: estimated, calibrated, actual and optimizable power in watts](docs/images/ecomain-solar-power-comparison.jpg)

#### 设置计算方式

1. 添加设备后，打开本地 ecoMain 条目的**配置**。在**测量类型**中勾选 ecoSolarMonitor 的**理论功率**和**实际功率**，然后保存。
2. 在**下一步操作**中选择 **ecoSolarMonitor 可优化功率**并提交，再选择**计算方式**。

> ![ecoMain: Select ecoSolarMonitor Optimizable Power under Next Action](docs/images/ecomain-configuration-actions.jpg)

---

> ![ecoSolarMonitor: Calculation methods and history settings with Automatic Calibration selected](docs/images/ecomain-solar-calibration.jpg)

使用**自动校准**时，请启用 Home Assistant Recorder，并保留两项功率的历史数据。**历史数据周期**可选系统上限，以及 **3、7、14 天**中短于该上限的周期。图中系统上限为 10 天，因此可选 3、7 或 10 天。

自动校准以 Home Assistant 设置的时区为准，只使用今天零点之前的数据。**起始时间**留空时，使用所选周期内的全部可用历史数据。若光伏系统经过调整，可填写调整时间以排除更早的数据。勾选**保存时清空起始时间**可取消这一限制。

> ![ecoSolarMonitor: History Period with 3 days, 7 days and the system maximum of 10 days](docs/images/ecomain-solar-history-period.jpg)

选择**保存**并点击**提交**。回到**设备设置**，选择**完成**并再次点击**提交**，更改才会生效。这些选项仅影响 Home Assistant 中的计算。

> ![ecoSolarMonitor: Start Time, Clear Start Time on Save and the Save action](docs/images/ecomain-solar-calibration-save.jpg)

---

> ![ecoMain: Finish selected in Setup Device to apply the new calculation settings](docs/images/ecomain-settings-finish.jpg)

重新打开 **ecoSolarMonitor 可优化功率**，查看已生效的设置。**当前状态**显示**已校准**时，可查看**有效历史**、**上次校准**、**比例系数**和**固定偏差**。

以上方仪表盘中的读数为例，用校准功率 **5,400 W** 减去实际功率 **4,200 W**，得到可优化功率 **1,200 W**。

> ![ecoSolarMonitor: Calibrated with 8 valid days out of 10, a slope of 0.9 and an offset of 0 W](docs/images/ecomain-solar-calibration-status.jpg)

---

> ![ecoSolarMonitor: All 14 device readings plus calibrated power at 5,400 W and optimizable power at 1,200 W](docs/images/ecomain-solar-calibrated-entities.jpg)

在自动校准模式下，首次校准成功前，`solar_calibrated_power` 和 `solar_optimizable_power` 均显示为**不可用**。学习期间，可通过**有效历史**查看所选周期内的有效天数。缺少任一实时功率读数时，这两个传感器也都不可用。实际功率达到或超过基准值时，可优化功率为 **0 W**，这是有效的计算结果。

### 有功功率转换与移除额外实体

在**下一步操作**中选择**添加有功功率取反/绝对值实体**。填写名称，选择**取反**或**绝对值**，再从下拉列表选择源实体并保存。

> ![ecoMain: Absolute Value with main_l1_power_rt selected in the source dropdown](docs/images/ecomain-transform-source.jpg)

如需删除，选择**移除额外实体**，选中目标实体后选择**下一步**并提交。选择**返回上一步**或**取消**会清空本次选择。最后在菜单中选择**完成**并提交，应用更改。

> ![ecoMain: Choose the extra entity to remove from the dropdown](docs/images/ecomain-remove-entity.jpg)

### 自定义公式实体

用测量数据创建新传感器，例如两路有功功率的差值或平均值。下方示例会创建独立的公式传感器。使用内置的[可优化功率](#solar-power)功能无需添加公式。

1. 先在**测量类型**中启用需要的测量类型，再选择**添加公式实体**。
2. 填写名称，选择**结果类型 / 单位**。
3. 在**选择源实体**中选择至少一个来源。来源按测量类型分组，可跨组选择。
4. 按页面显示的 `a`、`b` 等变量填写**公式表达式**，并检查计算结果的单位。

ecoSolarMonitor 的功率读数位于**有功功率 (W)**，累计和昨日/今日电量位于**有功电能（累计量，Wh）**；辐照度、组件温度、倾角和性能比各有分组。选项会显示实际名称和单位，例如 `solar_today_actual_energy (Wh)`。

从来源页继续会清空原表达式，编辑时也需重新填写。没有单位的结果可选择**数值（无单位）**。

> ![ecoMain: Extra Entities with Add Formula Entity selected](docs/images/ecomain-formula-add.jpg)

---

> ![ecoMain: Add Formula Entity with name and result type/unit](docs/images/ecomain-formula-setup.jpg)

---

> ![ecoMain: Select Source Entities with estimated and actual ecoSolarMonitor power in W](docs/images/ecomain-solar-formula-sources.jpg)

---

> ![ecoMain: Custom formula max(a-b,0) with estimated power as a and actual power as b](docs/images/ecomain-formula-expression.jpg)

| 公式           | 两路有功功率的计算结果     |
| ------------ | --------------- |
| `max(a-b,0)` | a 减 b，小于 0 时取 0 |
| `(a+b)/2`    | a 和 b 的平均有功功率   |

- 支持 `+`、`-`、`*`、`/`、括号及 `abs`、`min`、`max`、`round`。
- 用**编辑公式实体**修改名称、来源或公式；更换结果类型或单位需新建实体。
- 用**移除额外实体**删除公式。取消某类测量前，先删除使用它的公式。
- 数据缺失或无法计算时，结果显示为不可用。

### 安装设置（本地固件 139 及以上）

打开**配置 → 设备设置**，在**下一步操作**中选择**通道配置**。

#### 通道配置

1. 在**设备**中选择 ecoMain 或已选择且在线的 ecoSub。
2. 展开**通道 1**至**通道 10**，分别选择**相位**（**L1、L2 或 L3**）。固件 140 及以上还会显示**电流互感器**（**30 A** 或 **100 A**）。
3. 选择**保存**，返回菜单后选择**完成**。

> ![Meter selection for Channel Configuration](docs/images/ecomain-channel-device.jpg)

---

> ![An expanded channel showing its phase and current transformer](docs/images/ecomain-channel-configuration.jpg)

#### ecoSolarMonitor 配置

此页面需要固件 140 及以上，在选择 **ecoSolarMonitor** 后显示。

1. 填写**STC 下总最大功率**，单位 **W**，使用整数。
2. 填写组件的**Pmax 温度系数**，单位 **%/°C**，最多三位小数。
3. 在 **ecoMain、ecoSub 1、ecoSub 2、ecoSub 3** 列表中选择逆变器对应的**通道 1**至**通道 10**。
4. 列表留空会清除该组逆变器通道。
5. 选择**保存**，返回菜单后选择**完成**。

> ![ecoSolarMonitor: Configuration example with PV capacity (W), Pmax temperature coefficient (%/°C) and inverter channels](docs/images/ecomain-solar-configuration.jpg)

> **注意：设备设置保存后立即生效，之后取消配置也不会撤销。**

## 设备命名规则

集成条目创建后，默认标题格式如下：

- **本地模式：** `ecoMain <序列号> (Local)`
- **云端模式：** `ecoMain <序列号> (Cloud)`

示例：

- `ecoMain 12345678 (Local)`
- `ecoMain 12345678 (Cloud)`

---

## 实体命名规则与含义

下表同时列出测量含义和实际 HA 实体名称。自动化中请从 HA 实体页面复制完整的 `sensor.…` 实体 ID。额外实体使用配置时填写的名称，也可在 HA 中重命名。

### 测点与实体名称

ecoMain / ecoSub 的实体名称由下表的测点前缀和测量后缀组成：

| 测点       | 名称前缀                           | 范围                   |
| -------- | ----------------------------- | -------------------- |
| 主机分相     | `main_l1`、`main_l2`、`main_l3` | 仅本地                  |
| 主机三相合计   | `main_all`                    | 本地部分测量及云端            |
| 主机支路     | `main_ch1` … `main_ch10`      | 本地及云端                |
| 已选择的从机支路 | `sub1_ch1` … `sub3_ch10`      | 每台 ecoSub 十路，仅创建所选从机 |

从机没有独立的 L1/L2/L3、三相合计或频率实体。下表的“支路”包含主机十路和每台已选择从机的十路。

### 本地模式（Modbus）完整测量清单

固件 **136–138** 仅支持前三类；固件 **139 及以上**支持全部十二类。默认只选择前三类，其余需在**测量类型**中启用。这里的默认值指测量类型的选择状态；未选择的测量类型不会创建传感器。

| 测量类型   | HA 名称后缀 / 完整名称                   | 单位 | 主机分相 | 主机合计 | 支路  | 默认选择    |
| ------ | --------------------------- | ---- | ---- | ---- | --- | ------- |
| 有功功率   | `power_rt`                  | W    | ✓    | ✓    | ✓   | 是       |
| 正向有功电能 | `energy_fwd_total`          | Wh   | ✓    | ✓    | ✓   | 是       |
| 反向有功电能 | `energy_rev_total`          | Wh   | ✓    | ✓    | ✓   | 是       |
| 正向无功电能 | `reactive_energy_fwd_total` | varh | ✓    | ✓    | ✓   | 否       |
| 反向无功电能 | `reactive_energy_rev_total` | varh | ✓    | ✓    | ✓   | 否       |
| 视在电能   | `apparent_energy_total`     | VAh  | ✓    | ✓    | ✓   | 否       |
| 视在功率   | `apparent_power_rt`         | VA   | ✓    | ✓    | ✓   | 否       |
| 无功功率   | `reactive_power_rt`         | var  | ✓    | ✓    | ✓   | 否       |
| 电压     | `voltage_rt`                | V    | ✓    | —    | ✓   | 否       |
| 电流     | `current_rt`                | A    | ✓    | —    | ✓   | 否       |
| 功率因数   | `power_factor_rt`           | 无单位  | ✓    | —    | ✓   | 否       |
| 频率     | `main_frequency_rt`（完整名称）    | Hz   | —    | —    | —   | 否，仅主机一个 |

表中单位为原生单位，HA 可按用户设置转换显示。

示例：`main_l1_power_rt` 是主机 L1 有功功率，`main_all_reactive_power_rt` 是主机三相合计无功功率，`main_ch1_voltage_rt` 是主机通道 1 电压，`sub1_ch1_reactive_energy_fwd_total` 是从机 1 通道 1 正向累计无功电能。

#### 电流互感器（CT）方向

CT 箭头标识正方向。`energy_fwd_total` 记录正向有功电能，`energy_rev_total` 记录反向有功电能；无功电能同样区分正反方向。`_rt` 表示瞬时值，`_total` 表示累计值。

<a id="solar-entities"></a>

### ecoSolarMonitor

ecoSolarMonitor 属于当前 ecoMain，提供以下十四种测量类型。前五种默认选择，昨日/今日等其他测量类型可按需启用。

| 测量类型 | HA 实体名称 | 单位 | 默认选择 |
| --- | --- | --- | --- |
| 辐照度 | `solar_irradiance` | W/m² | 是 |
| 倾角 | `solar_tilt_angle` | ° | 是 |
| 组件温度 | `solar_module_temperature` | °C | 是 |
| 实际功率 | `solar_actual_power` | W | 是 |
| 理论功率 | `solar_estimated_power` | W | 是 |
| 性能比 | `solar_performance_ratio` | % | 否 |
| 累计实际电量 | `solar_actual_energy` | Wh | 否 |
| 累计理论电量 | `solar_estimated_energy` | Wh | 否 |
| 昨日性能比 | `solar_yesterday_performance_ratio` | % | 否 |
| 昨日理论电量 | `solar_yesterday_estimated_energy` | Wh | 否 |
| 昨日实际电量 | `solar_yesterday_actual_energy` | Wh | 否 |
| 今日性能比 | `solar_today_performance_ratio` | % | 否 |
| 今日理论电量 | `solar_today_estimated_energy` | Wh | 否 |
| 今日实际电量 | `solar_today_actual_energy` | Wh | 否 |

今日电量每天重新累计；昨日电量和昨日性能比显示前一天的数据。

> ![ecoSolarMonitor: All fourteen enabled readings with names and units](docs/images/ecomain-solar-entities-all.jpg)

除上述 14 项测量外，启用[可优化功率](#solar-power)后，两种计算方式都会新增 `solar_optimizable_power`（W）。**自动校准**还会新增 `solar_calibrated_power`（W）。

### 云端模式完整测量清单

云端的**有功功率**和**有功电能（累计及每分钟增量）**默认均选中，适用于主机合计及所选设备的通道。云端不提供分相测量。

| 测量类型 | 含义 | HA 名称后缀 | 单位 |
| --- | --- | --- | --- |
| 有功功率 | 1 分钟平均有功功率 | `power_avg_1m` | W |
| 有功电能（累计及每分钟增量） | 1 分钟有功电能增量 | `energy_total_1m` | Wh |
| 有功电能（累计及每分钟增量） | 累计有功电能估算值 | `energy_accumulated` | Wh |

例如主机合计为 `main_all_power_avg_1m`、`main_all_energy_total_1m`、`main_all_energy_accumulated`；支路可替换前缀为 `main_ch1` 或 `sub1_ch1`。

能源面板请选择 `energy_accumulated` 对应的累计实体，不要选择 `energy_total_1m` 分钟增量。云端累计值是估算值，断网或重启可能造成误差。

### ecoPlug 实体

每个 ecoPlug 固定提供以下三个云端实体：

| 测量含义 | HA 实体名称 | 单位 |
| --- | --- | --- |
| 插座开关 | 使用插座设备名称 | — |
| 有功功率 | `power_rt` | W |
| 累计有功电能 | `energy_total` | kWh |

ecoPlug 电能单位为 kWh，ecoMain 为 Wh。

### ecoMain 额外实体

额外实体需要手动配置，可用于本地或云端 ecoMain：

| 操作    | 来源与结果                        |
| ----- | ---------------------------- |
| 取反    | 单个有功功率来源，结果为 `-a`            |
| 绝对值   | 单个有功功率来源，结果为 `abs(a)`        |
| 总和    | 多个同类型有功功率或累计有功电能来源，结果为总和     |
| 平均值   | 多个同类型有功功率或累计有功电能来源，结果为平均值    |
| 自定义公式 | 已启用且受支持的测量来源；允许跨类型组合，需自行确认单位 |

公式可选择功率、电能、电压、电流、功率因数、频率或无单位数值等结果类型；请选用与计算结果一致的类型和单位。配置与表达式规则见上文“自定义公式实体”。

---

## 常见问题 / 故障排查

### Q1：ecoMain 没有出现在“已发现（Discovered）”列表中

**可能原因：**

- ecoMain 和 Home Assistant 不在同一网段 / VLAN。
- 路由器或防火墙阻断了多播 / mDNS 流量。

**排查建议：**

1. 确认 ecoMain 与 Home Assistant 在同一网络（同一个子网或 VLAN）。
2. 检查路由器设置，确保多播 / mDNS 被允许在相关接口之间转发。
3. 如仍无法自动发现，可改用 **“手动设置（本地）”**，直接填入 IP 和序列号。

---

### Q2：提示“未找到兼容的设备”

- **本地**：检查 ecoMain 是否上电、接入局域网；自动发现失败时改用**手动设置（本地）**。
- **云端**：检查 ecoMain 是否已绑定到当前 enecess App 账号。

---

### Q3：提示“无法连接到设备”

检查 IP / 主机名、网络连接和防火墙，确认 Home Assistant 能访问设备的 **TCP 502 端口**。设备正在重启时请稍后重试；固件低于 **136** 时，先使用官方工具更新。

---

### Q4：本地配置需要什么固件版本？

最低为 **136**；更多测量和安装功能见开头的固件说明。可通过官方 enecess 工具或 App 更新；不清楚更新方法时，请联系安装服务商或官方支持。

---

### Q5：提示“无法连接到云服务”

检查 Home Assistant 的互联网连接和 DNS。若 enecess 云服务暂时不可用，请稍后重试。

---

### Q6：提示“用户名或密码无效”

请使用 enecess App 的同一账号和密码。先尝试在 App 中登录；如仍失败，请在 App 中找回账号或重置密码，再回到集成中填写。

---

### Q7：提示“该设备已配置”

同一 ecoMain 不能以相同连接方式重复添加。进入**设置 → 设备与服务**找到已有条目，通过**配置**调整；如需更换设备或连接方式，再移除并重新添加。

---

### Q8：添加后还能修改哪些配置？

ecoMain 可调整所选子设备、测量类型、额外实体及本地安装设置；ecoPlug 可调整所选插座。详见上文“配置与调整”。更换设备类型、添加方式或 ecoMain 主设备时，需要重新添加条目。

---

### Q9：更新集成后，原有条目不工作了

先查看对应版本的发布说明并按升级指引处理；如需重新配置，再移除旧条目并重新添加。

---

### Q10：为什么只看到部分从机或部分通道？

检查子设备的供电和接线，并在**配置**中选择设备、启用所需**测量类型**，最后选择**完成**。

新添加的子设备需要在线；已选择的设备离线后会保留，传感器显示不可用。取消设备或测量前，先移除依赖的额外实体。

---

### Q11：为什么有的值总是 0，或者出现负值？

- **CT 方向**：检查箭头是否与预期电流方向一致；方向反了可能导致负功率或反向电能增加。
- **没有负载**：设备未用电时，功率和电量变化会接近 0。
- **云端延迟**：云端提供分钟平均功率和分钟电量，变化比本地读数慢。

`*_energy_fwd_total` 表示正向累计电能，`*_energy_rev_total` 表示反向累计电能。

---

### Q12：云端模式下为什么没有 L1/L2/L3 分相实体？

分相测量仅在本地模式提供。云端提供主机合计和通道的分钟平均功率、分钟电量增量及累计电量估算值，名称见上文云端实体表。

---

### Q13：数据多久更新一次？

本地 ecoMain 默认每 **5 秒**轮询一次。可在 **配置 → 设备设置 → Modbus 轮询间隔** 中选择 **1、5、10、30 或 60 秒**。云端数据约每 **60 秒**更新。云端功率和电量本身按分钟统计，实际变化会较慢。

---

### Q14：云端账号与密码如何保存？

云端登录信息保存在 Home Assistant 的配置中，用于后续连接。请保护好 Home Assistant 和备份；不再需要云端访问时，可移除集成条目。

---

## 支持与反馈

如果你在使用过程中遇到问题，欢迎反馈：

- 尽量附上 Home Assistant 的相关日志。
- 说明你的添加方式（本地自动 / 本地手动 / 云端）。
- 描述你的 ecoMain / ecoSub 型号、安装方式及网络环境。
- 附上界面中的具体错误提示。
