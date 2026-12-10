# Sign (Community) — Odoo 20

Odoo Community 没有企业版 Sign，本模块提供模板、一次性签署链接、在线手写签名与盖章件归档。

![签名请求列表](docs/images/09-sign-list.png)

## 功能

- **模板**：上传待签文件（PDF / 图片）；
- **签署请求**：从模板生成请求，填签署人姓名/邮箱，生成唯一公开签署链接；
- **在线签署**：签署页画布手写签名，提交后回填签名图与日期；
- **盖章件**：PDF 文件自动生成带签名与日期的成品，可下载；
- **审计**：单据集成 `mail.thread`，记录发送、签署、作废动作与签署 IP / 时间；
- **失效控制**：作废后 `/document`、`/signed` 立即 404；
- **两级权限**：Sign User / Manager，记录按公司隔离。

![签署请求表单](docs/images/10-sign-form.png)

## 安装

```bash
cp -r sign_community /opt/odoo-addons/
sudo systemctl stop odoo
sudo -u odoo /usr/bin/odoo -c /etc/odoo/odoo.conf -d <db> -i sign_community --stop-after-init
sudo systemctl start odoo
```

依赖：`base`、`mail`、`portal`。生成盖章件需要 Python 包 `pypdf`。

## 修复记录（20.0.1.1.0）

| 问题 | 影响 | 修复 |
| --- | --- | --- |
| 无 `mail.thread` | 在 controller 中 `message_post` 即 500；签署无审计 | 依赖补 `mail`，`_inherit` 增加 `mail.thread`，表单加 chatter |
| 盖章件生成失败静默 | 非 PDF / 缺 pypdf 时用户拿不到任何提示 | 失败时 `message_post` 警告；新增 `sealed_missing` 计算字段 + 表单警示条 |
| 作废后仍可下载 | 合同原文泄露 | `/document`、`/signed` 在 `state == 'cancel'` 时 `not_found()` |
| 无附件也能发送 | 发出空链接 | `action_send` 要求 `datas` 存在，并留言记录链接 |

完整技术说明见 [docs/技术指南.md](docs/技术指南.md)，操作说明见 [docs/用户指南.md](docs/用户指南.md)。

## 多语言

- 内置 `i18n/zh_CN.po` 与 `i18n/sign_community.pot`：界面标签、按钮、报错与 chatter 消息均已汉化。
- 升级后刷新译文：`sudo -u odoo /usr/bin/odoo -c /etc/odoo/odoo.conf -d <db> -u sign_community --i18n-overwrite --stop-after-init`。
- 仓库内文档截图取自英文界面，中文环境下同样的按钮与提示显示为中文。

## 许可

LGPL-3.0，见 [LICENSE](LICENSE)。
