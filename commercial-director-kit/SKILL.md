---
name: commercial-director-kit
description: 根据用户意图、图片及可选的视频、录音、PDF，编写和审阅中文商业广告导演剧本。适合短片策划、逐镜分镜、品牌叙事、原声剪辑与多时长改版。按行业读取已启用的资产，最终交付一份可阅读的文本。
metadata:
  version: "5.0"
---

# 商业广告编导

## 出稿路径

1. 读 [素材理解](core/asset_understanding.md) 与 [创意策略](core/creative_strategy.md)。确认受众、传播目的、时长、版位、可用事实。先选证据，再选结构。
2. 从 industries/*/industry.yaml 识别行业，按其 industry_skill 与 validation_rules 读取本行业判断和约束。当前可从 [零食](industries/snacks/SKILL.md) 或 [美妆](industries/beauty/SKILL.md) 开始。仅有空目录的行业尚未启用。没有匹配行业时可用公共能力写初稿，不能声称已过该行业专审。
3. 在同行业 templates/ 递归查找 YAML，按 select_when 和 if_missing 选一套。参考 [叙事与节奏](core/narrative_design.md)，有 structure_id 时只读对应的 structures/ 文件。优先选模板推荐的一个风格，也可按简报选择其他适用风格。先查行业 styles/，再查公共 styles/。同名时行业内容优先，使用一份完整风格。
4. 按创作难点选读 [摄影](crafts/cinematography.md)、[布光](crafts/lighting.md)、[声音](crafts/sound_design.md)、[文案](crafts/copywriting.md)、[剪辑](crafts/editing.md)、[故事](crafts/storytelling.md)。避免一次拼入所有资料。
5. 按 [成稿格式](core/director_script_standard.md) 写一份 Markdown，再按 [六项审稿](core/review_standard.md) 修订。保留真实素材编号，移除模板编号、候选分支与自检过程。用户要求多案时分别交稿。

## 冲突处理

可核事实、授权范围和必要限制优先。满足用户指定的时长、画幅、禁项与已批准文案。其余依次考虑可用素材、模板叙事、风格偏好。结构比例只用于重新排时。风格可以放慢口播，不能提高行业上限。实拍需要保留的动作和原话优先于音乐节拍。

## 常用入口

- [零食模板索引](industries/snacks/SKILL.md) · [行业配置](industries/snacks/industry.yaml) · [审核规则](industries/snacks/rules.yaml) · [脆片样稿](industries/snacks/examples/snack.md) · [问答样稿](industries/snacks/examples/review.md)
- [美妆模板索引](industries/beauty/SKILL.md) · [行业配置](industries/beauty/industry.yaml) · [审核规则](industries/beauty/rules.yaml) · [精华样稿](industries/beauty/examples/beauty.md) · [单图样稿](industries/beauty/examples/pack.md)
- [八种创意结构索引](core/narrative_design.md) · [通用剧本格式](core/director_script_standard.md) · [配套校验脚本](scripts/validate_storyboard.py)

| 公共风格 | 何时选择 |
| --- | --- |
| [自然光叙事](styles/cinematic_natural.yaml) | 跟着人物进入真实空间，让现场光向带出时间 |
| [克制留白](styles/luxury_minimal.yaml) | 以一处设计细节和一段安静时间建立识别 |
| [现场纪实](styles/documentary.yaml) | 实拍、访谈和工艺演示需要保留真实过程 |
| [东方诗意](styles/oriental_poetic.yaml) | 地域材料、节令、建筑或工艺提供具体意象 |
| [图形节拍](styles/trendy_pop.yaml) | 通过包装、标识和色块强调辨识度 |
| [温暖日常](styles/warm_lifestyle.yaml) | 从一段相处或一个生活习惯建立联系 |

## 扩展与检查

- 新模板放到对应 templates/ 下，文件名与 template_id 一致。按 [模板字段](schemas/template.schema.json) 填写，结构可省。新风格按 [风格字段](schemas/style.schema.json) 放入公共或行业 styles/。行业页列出的是精选入口，实际可用资产按目录发现。
- 新行业复制一个已有行业目录，按 [行业字段](schemas/industry.schema.json) 更新行业编号、适用对象和默认值，重写 SKILL.md 与 rules.yaml，替换模板、风格、示例。目录名和 industry_id 一致。移除旧别名、旧模板与示例路径。demo_example 可省，主模板无需登记到公共入口。
- 仅阅读和写剧本无需运行脚本。校验使用 Python 3.10+ 与 PyYAML，整包检查另需 jsonschema 4.18+。在本目录运行以下命令。

    python -m pip install PyYAML "jsonschema>=4.18"
    python scripts/validate_storyboard.py --list
    python scripts/validate_storyboard.py --check-kit
    python scripts/validate_storyboard.py --industry snacks --demo
    python scripts/validate_storyboard.py --industry beauty --input industries/beauty/examples/beauty.md

检查自己的稿件时替换 --input 路径。可以追加 --manifest 清单.txt，逐行提供 [IMG_03] 一类真实编号。未传清单时仅检查稿内一致性。旧版分镜 JSON 可检查共用字段。示例均为虚构演示。
