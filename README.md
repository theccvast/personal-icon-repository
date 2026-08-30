<div align="center">

# Personal Icon Repository - 个人图标仓库

<p><em>本地 Docker 部署的轻量图标仓库：统一管理自上传图标与远程 Git 图标库</em></p>

[![GitHub stars](https://img.shields.io/github/stars/theccvast/personal-icon-repository)](https://github.com/theccvast/personal-icon-repository/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/theccvast/personal-icon-repository)](https://github.com/theccvast/personal-icon-repository/network)
[![GitHub issues](https://img.shields.io/github/issues/theccvast/personal-icon-repository)](https://github.com/theccvast/personal-icon-repository/issues)
[![许可证](https://img.shields.io/badge/license-MIT-blue)](https://github.com/theccvast/personal-icon-repository/blob/main/LICENSE)

</div>

## 项目说明

Personal Icon Repository 是一个本地 Docker 部署的轻量图标仓库，用于统一管理：

- 用户自行上传的图标（Upload）；
- 从远程公开 Git 图标库同步下来的图标（Library）；
- 对外提供的稳定图标访问链接（ID 链接与路径链接）；
- 图标库的增量同步、异常检查和重复整理。

## 核心能力

- 上传：支持 SVG、PNG、JPG/JPEG、WebP、GIF、ICO、AVIF 七种格式，单文件最大 10 MB；批量上传以文件夹为单位，同名覆盖需二次确认；
- Library：添加公开 HTTPS Git 仓库作为图标库，使用 partial clone 增量同步，自动生成缩略图与同步记录；
- 外链：`/I_<icon_id>` 稳定 ID 链接（可带扩展名 `/I_<icon_id>.<ext>`），无需认证即可被 Homepage、书签页等外部服务直接引用；
- 管理：管理页面受密码保护，提供图标浏览、搜索、复制链接、放大预览、删除，以及待处理事项与通知中心；
- 数据：SQLite 单文件索引 + 图标资源目录，轻量、可备份。

## 快速开始

### docker run

```bash
docker run -d \
  --name=personal-icon-repository \
  -p 50560:50560 \
  -v /path/to/config:/app/config \
  -v /path/to/icons:/app/icons \
  --restart=always \
  ghcr.io/theccvast/personal-icon-repository:latest
```

### docker-compose

```yml
services:
  personal-icon-repository:
    image: ghcr.io/theccvast/personal-icon-repository:latest
    container_name: personal-icon-repository
    ports:
      - 50560:50560
    volumes:
      - /path/to/config:/app/config
      - /path/to/icons:/app/icons
    # 可选：自定义站点名称与复制图标链接使用的服务根地址（见“站点名称”与“复制图标地址”）
    #environment:
    #  - ICON_REPOSITORY_SITE_NAME=Personal Icon Repository
    #  - CUSTOM_URL=https://icons.example.com
    # 同步需要访问 GitHub；网络受限时可取消注释并填写代理地址。
    #  - all_proxy=http://192.168.1.2:7890
```

如需使用 Docker Hub，将上述 `image:` 改为 `ccvast/personal-icon-repository:latest`。

## 站点名称

页面标签标题中的站点名称可通过环境变量 `ICON_REPOSITORY_SITE_NAME` 配置，默认值为 `Personal Icon Repository`。该值只影响浏览器标签页标题，不影响图标链接、上传或数据存储。

## 目录与持久化

- `/app/config`：SQLite 数据库（`icon-library.sqlite3`）与持久化配置，部署时必须独立映射；
- `/app/icons`：图标资源（`upload/`、`libraries/`、`thumbnails/`）与系统私有发布目录，部署时必须独立映射。

容器重建后，自上传图标、同步下来的图标、缩略图与数据库设置均可保留。

## 使用说明

- 首次启动：全新数据卷首次访问管理页面时，会引导设置访问密码（可跳过）；之后可在设置页随时补设、修改或清除；
- 忘记密码：进入容器后执行 `reset-password`，即可将登录密码重置为默认值 `password`，重置后请尽快在设置页修改；
- 图标管理：`/icons` 为默认页，可浏览、搜索、筛选（全部 / Upload / 各 Library）图标；
- 上传：在图标管理页内上传单文件或批量上传，重名时按提示进行二次确认；
- 添加 Library：填写公开 HTTPS Git 仓库地址，首次同步成功后即可浏览与引用；同一仓库不能重复添加；
- 待处理与通知：待处理事项（远端先删、路径冲突、重复候选）需要用户决定；通知中心保留同步失败等已发生事实。

## Browser Extension Access 启用（可选）

在管理页「设置 → Browser Extension Access」中启用，并填写一个扩展专用密码即可；保存时由服务端自动转为哈希存储，不会显示明文。之后在插件“设置”页填入同一服务地址与密码即可连接。该密码与管理密码相互独立。

未启用时 `/api/browser/*` 返回 404，插件不可用。

若需脱离管理页面直接配置（仅高级使用），可编辑 `/app/config/homepage_adapter.json`：

```json
{
  "homepage_icon_base_url": "",
  "browser_extension_enabled": true,
  "browser_extension_password_hash": "<扩展密码的 scrypt 哈希>"
}
```

`homepage_icon_base_url` 可选：填写后写入 `bookmarks.yaml` 的 icon 使用该前缀；留空则使用 PIR 默认图标地址（相对 `/I_<id>` 或 `ICON_REPOSITORY_BASE_URL`）。Homepage 写入还需容器挂载完整 Homepage 配置目录并设置 `ICON_REPOSITORY_HOMEPAGE_CONFIG_DIR` 指向含 `bookmarks.yaml` 的目录。

## 复制图标地址

复制图标链接时使用的服务根地址按以下优先级确定：

1. 管理页设置中的“自定义复制地址”；
2. 环境变量 `CUSTOM_URL`；
3. 当前浏览器正在访问的服务地址。

设置页填写“自定义复制地址”后优先于 `CUSTOM_URL`；清空并保存后恢复使用 `CUSTOM_URL`；两者都未配置时使用当前访问地址。该设置只影响复制的链接，不影响图标显示、上传或保存。默认复制模式为 ID 链接，可在设置中切换为路径链接，并可选择 ID 链接是否带扩展名。

## 部署安全

容器建议仅在可信网络内使用。外链（图标访问链接）保持无需认证，可被外部服务直接引用。

## 数据备份

备份即备份映射的两个目录：`/app/config`（SQLite 数据库与配置）与 `/app/icons`（图标资源与缩略图）。备份前建议先停止容器，或先对 SQLite 执行 WAL checkpoint 再复制，避免复制到不一致的数据库文件。

## 赞助（请我喝奶茶🧋）

<img src="preview/wechat.jpg" alt="微信赞助二维码" width="400" height="600"><img src="preview/alipay.jpg" alt="支付宝赞助二维码" width="400" height="600">

## 上游与许可证

- 上游项目：[xushier/HD-Icons-docker](https://github.com/xushier/HD-Icons-docker)
- HD-Icons 图标库：[xushier/HD-Icons](https://github.com/xushier/HD-Icons)
- 本项目代码遵循 [MIT 许可证](LICENSE)。
- 上游版权声明与许可证文本见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

本项目为独立实现，架构上不依赖上游仓库；HD-Icons 仅作为预配置的远程图标库来源。

## 免责声明

本仓库中的产品名称、商标和注册商标归其各自权利人所有。图标仅用于仪表盘中的识别用途，不代表相关权利人对本项目的认可或背书。
