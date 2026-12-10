# Changelog

## 20.0.1.1.1 (2026-12-10)

### 修复
- 补齐 zh_CN 翻译：分组标题、状态守卫报错、chatter 提示全部汉化。
- 修正 po 条目缺 `#: code:addons/...` 引用与 `#. odoo-python` 注释导致译文不生效；重新导出 `sign_community.pot`，避免 `polib.merge` 把新条目标为 obsolete。

## 20.0.1.1.0 (2026-12-10)

### 修复
- 依赖补 `mail`，`sign.request` 继承 `mail.thread`，表单增加 chatter，签署/发送/作废均留痕。
- 盖章件生成失败（非 PDF / 缺 pypdf）时写入警告消息；新增 `sealed_missing` 计算字段与表单警示条。
- `/document`、`/signed` 在请求作废时返回 404，避免作废合同仍可下载。
- `action_send` 要求存在待签文件，并留言记录签名链接。

### 测试
- 作废件两个下载路由 404；PNG 件签署 200 且 `sealed_missing=True`；PDF 件签署生成 2 页盖章件，签订日期两处正确回填。

## 20.0.1.0.0
- 初版：模板、签署请求、公开签署页、签名归档。
