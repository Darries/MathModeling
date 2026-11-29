# ui-ux-pro-max

[技能入口](../../.agents/skills/ui-ux-pro-max/SKILL.md) · [上游固定版本 968fb31](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/968fb3156775cd86f2b2be8652fa25971b9ecacd) · [MIT 许可证](../../.agents/skills/ui-ux-pro-max/LICENSE)

适合设计建模结果展示页面和交互式仪表盘。输入产品类型或具体交互问题，可检索本地设计资料。搜索脚本依赖 Python 3 标准库，读取随技能分发的数据。选择持久化选项时会写入指定输出目录。

Codex 在技能目录用以下命令试查键盘焦点，得到一条来自 ux-guidelines.csv 的建议，要求交互控件具有可见焦点。此检查覆盖本地检索。

```sh
python scripts/search.py "keyboard focus" --domain ux -n 1
```
