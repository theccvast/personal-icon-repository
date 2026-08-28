"""Homepage Adapter 扩展组件（Phase T）。

负责对 Homepage `bookmarks.yaml` 的读取与安全写入；不参与图标检索/排序/
冲突决策。浏览器插件专用密码与 Homepage Icon Base URL 使用独立的配置存储
（方案 B），不进入 PIR Global settings。
"""
