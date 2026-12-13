"""检查导演剧本 Markdown 或既有分镜 JSON。Python 3.10+，需 PyYAML，--check-kit 还需 jsonschema。"""
import argparse
import json
import re
import sys

try:
    import yaml
except ImportError:
    sys.exit("请先安装 PyYAML")
from decimal import Decimal as D, InvalidOperation
from pathlib import Path

NUMBER = r"\d+(?:\.\d+)?"
RANGE = rf"({NUMBER})\s*[-–—~至]\s*({NUMBER})\s*(?:秒|s)"
HEAD = re.compile(rf"(?m)^\s*(?:#+\s*)?({RANGE})\s*[|｜]\s*镜头\s*(\d+)\s*[|｜]\s*(.+?)\s*$")
ID = re.compile(r"\[((?:IMG|VID|AUD|PDF)_\d+)\]")
FIELD = re.compile(r"(?m)^[ \t]*[-*][ \t]+([^：:\n]+?)\s*[：:][ \t]*(.*)$")
FIELDS = dict(material_source="素材使用", camera_movement="景别与运镜", visual_content="画面内容",
              lighting_and_texture="光影与质感", audio_design="声音设计", voiceover="口播旁白",
              overlay_text="后期花字", transition="转场衔接")
META = "素材清单 核心主体与视觉特征 可用事实 未核与处理 目标受众 核心传播价值 创意概念 情绪曲线 画幅 总时长 口播上限 摄影语言 影调与声音 安全区 视觉还原要求".split()
VAGUE = r"高级感|电影感|氛围感|精美|酷炫|绝绝子|质感拉满|科技感十足|很有质感"
ROOT = Path(__file__).resolve().parents[1]


def read_yaml(path):
    value = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} 应为 YAML 对象")
    return value


def catalogs():
    index = {}
    for path in sorted((ROOT / "industries").glob("*/industry.yaml")):
        item = read_yaml(path)
        key = item["industry_id"]
        if key != path.parent.name:
            raise ValueError(f"行业编号与目录不一致 {path}")
        for alias in [key, *item.get("aliases", [])]:
            if alias in index:
                raise ValueError(f"行业编号或别名重复 {alias}")
            index[alias] = item
    return index


def resolve(industry):
    index = catalogs()
    if industry not in index:
        raise ValueError("请用 --industry 指定已启用的行业，可选 " + ", ".join(index))
    item = index[industry]
    folder = ROOT / "industries" / item["industry_id"]
    if item["validation_rules"] != "rules.yaml" or item["industry_skill"] != "SKILL.md":
        raise ValueError(f"入口或规则文件名不符 {folder}")
    rules = read_yaml(folder / item["validation_rules"])
    if rules["industry_id"] != item["industry_id"] or not (folder / item["industry_skill"]).is_file():
        raise ValueError(f"规则与行业不匹配或入口不存在 {folder}")
    return folder, item, rules


def assets(folder, key):
    result = {}
    for path in sorted(folder.rglob("*.yaml")):
        data = read_yaml(path)
        name = data[key]
        if name in result or path.stem != name:
            raise ValueError(f"文件名不匹配或编号重复 {path}")
        result[name] = (path, data)
    return result


def inventory():
    result = dict(structures=list(assets(ROOT / "structures", "structure_id")),
                  styles=list(assets(ROOT / "styles", "style_id")), industries={})
    for key, spec in catalogs().items():
        if key == spec["industry_id"]:
            folder, _, _ = resolve(key)
            result["industries"][key] = {
                "name": spec["name"],
                "templates": list(assets(folder / "templates", "template_id")),
                "styles": list(assets(folder / "styles", "style_id"))}
    return result


def phrase_match(words, line):
    return next((w for w in words if w and w in line), None)


def number(v):
    n = D(str(v))
    if not n.is_finite():
        raise ValueError("时间或语速必须是有限数字")
    return n


def first_number(s):
    m = re.match(NUMBER, s)
    return number(m[0]) if m else D(0)


def count_chinese_speech_chars(text):
    if text.strip() in ("无", "无口播", "无旁白", "—", "-"):
        return 0
    clean = re.sub(r"[（(]\s*" + RANGE + r"\s*[）)]|[（(]\d+\s*字[）)]", "", text)
    return sum(c.isalnum() for c in clean)


def ids(text):
    return set(ID.findall(text))


def fields(text):
    result = {}
    for key, value in FIELD.findall(text):
        if key in result:
            raise ValueError(f"重复字段 {key}")
        result[key.strip()] = value.strip()
    return result


def read_markdown(text):
    clean = text.replace("**", "").replace(chr(96), "")
    matches = list(HEAD.finditer(clean))
    if not matches:
        raise ValueError("未识别分镜，请按规范填写秒数、镜号与任务")
    meta = fields(clean[:matches[0].start()])
    shots = []
    for m, nxt in zip(matches, matches[1:] + [None]):
        body = clean[m.end():nxt.start() if nxt else None]
        row = fields(body)
        shot = {key: row.get(label, "") for key, label in FIELDS.items()}
        shot.update(shot_id=int(m[4]), start_sec=m[2], end_sec=m[3],
                    duration_sec=number(m[3])-number(m[2]), raw=body)
        shots.append(shot)
    return dict(meta=meta, shots=shots, raw=clean,
                target_duration_sec=first_number(meta.get("总时长", "")),
                max_chars_per_sec=first_number(meta.get("口播上限", "")),
                asset_manifest_ids=sorted(ids(meta.get("素材清单", ""))))


def validate_director_script(data, industry=None, manifest=None):
    _, config, rules = resolve(industry)
    industry = config["industry_id"]
    limit = number(rules["max_chars_per_sec"])
    color_rules = rules.get("color_check")
    errors, warnings = [], []
    md = "meta" in data
    meta = data.get("meta", {})
    target = number(data.get("target_duration_sec", 0))
    rate = number(data.get("max_chars_per_sec", limit))
    declared = {str(v).strip("[]") for v in data.get("asset_manifest_ids", [])}
    shots = data.get("shots", [])
    if md:
        for key in META:
            if not meta.get(key):
                errors.append("全局缺少 " + key)
        if re.search(r"9[:：]16", meta.get("画幅", "")) and not re.search(
                r"14%\s*[-–—~至]\s*65%", meta.get("安全区", "")):
            warnings.append("请核对竖版安全区和实际平台遮罩")
        raw = data["raw"]
        for ref in sorted(ids(raw) - declared):
            errors.append(f"[{ref}] 未在稿内清单声明")
        for ref in re.findall(r"\[((?:IMG|VID|AUD|PDF)_[^\]\n]*)\]", raw):
            if not ID.fullmatch("[" + ref + "]"):
                errors.append(f"无效素材编号 [{ref}]")
    if manifest is not None:
        for ref in sorted(declared - manifest):
            errors.append(f"[{ref}] 不在外部清单")
    if not shots or target <= 0:
        errors.append("分镜不能为空，总时长必须为正")
    if not 0 < rate <= limit:
        errors.append(f"口播上限须大于零且不超过 {limit} 字/秒")
    lengths = {}
    if md:
        listing = meta.get("素材清单", "")
        for item in re.finditer(r"\[((?:VID|AUD)_\d+)\]([^\[]*)", listing):
            sec = re.search(rf"({NUMBER})\s*(?:秒|s)", item[2])
            if sec:
                lengths[item[1]] = number(sec[1])
            else:
                warnings.append(f"[{item[1]}] 未声明原片时长，请人工复核源区间")
        for ref, a, b in re.findall(rf"\[((?:VID|AUD)_\d+)\]\s*{RANGE}", meta.get("影调与声音", "")):
            if number(a) >= number(b) or (ref in lengths and number(b) > lengths[ref]):
                errors.append(f"全局 [{ref}] 源区间无效或超出素材时长")
    cursor = total = D(0)
    for i, shot in enumerate(shots, 1):
        prefix = f"镜头 {i:02} "
        if int(shot.get("shot_id", -1)) != i:
            errors.append(prefix + "编号不连续")
        dur = number(shot.get("duration_sec", 0))
        start = number(shot.get("start_sec", cursor))
        end = number(shot.get("end_sec", start + dur))
        if dur <= 0 or end - start != dur or start != cursor:
            errors.append(prefix + f"时间不连续或长度不符，应从 {cursor} 秒开始")
        total += dur
        cursor = end
        value = {k: str(shot.get(k) or "").strip() for k in FIELDS}
        for k, label in FIELDS.items():
            if not value[k] and (md or k in ("camera_movement", "visual_content")):
                errors.append(prefix + "缺少" + label)
        body = shot.get("raw") or " ".join(value.values())
        bound = {str(v).strip("[]") for v in shot.get("asset_bindings", [])}
        for ref in sorted((ids(body) | bound) - declared):
            errors.append(prefix + f"未知素材 [{ref}]")
        source = value["material_source"]
        if md and not ids(source) and not re.search(r"创作|用户文案|用户确认", source):
            errors.append(prefix + "未交代素材编号或创作依据")
        if "复用" in source:
            for ref in re.findall(r"\[((?:VID|AUD)_\d+)\]", source):
                part = source.split("[" + ref + "]", 1)[1].split("[", 1)[0]
                segment = re.search(RANGE, part)
                if not segment or number(segment[1]) >= number(segment[2]):
                    errors.append(prefix + f"[{ref}] 缺少有效源入出点")
                elif ref in lengths and number(segment[2]) > lengths[ref]:
                    errors.append(prefix + f"[{ref}] 源出点超过素材时长 {lengths[ref]} 秒")
                elif number(segment[2]) - number(segment[1]) != dur:
                    warnings.append(prefix + f"[{ref}] 源区间与镜长不同，核对片中占用时间")
        vo, overlay = value["voiceover"], value["overlay_text"]
        window = dur
        for label, line in (("口播", vo), ("花字", overlay)):
            intervals = re.findall(RANGE, line)
            if md and label == "花字" and line not in ("无", "—", "-") and not intervals:
                errors.append(prefix + "花字缺少片中起止时间")
            if len(intervals) > 1:
                warnings.append(prefix + label + "含多个时段，须核对实际重叠")
            for a, b in intervals:
                if not start <= number(a) < number(b) <= end:
                    errors.append(prefix + label + "时间超出分镜或顺序错误")
                if label == "口播":
                    window = number(b)-number(a)
        chars = count_chinese_speech_chars(vo)
        if chars > int(window * rate):
            errors.append(prefix + f"口播约 {chars} 字，可用 {window} 秒，最多 {int(window * rate)} 字")
        if re.search("[a-zA-Z0-9]", re.sub(RANGE, "", vo)):
            warnings.append(prefix + "数字或外语请改为实际读音再计时")
        visual = " ".join(value[k] for k in ("visual_content", "camera_movement", "lighting_and_texture"))
        if hit := re.search(VAGUE, visual):
            errors.append(prefix + f"将“{hit[0]}”改为可观察的摄影指令")
        public = " ".join((value["visual_content"], vo, overlay, value["audio_design"]))
        if hit := phrase_match(rules["blocked_phrases"], public):
            errors.append(prefix + f"高风险表达“{hit}”，请改写或人工复核")
        flag = phrase_match(rules["review_phrases"], public)
        common_flag = re.search(r"第一名|销量第一|全网最低|[0-9]+%", public)
        if flag or common_flag:
            warnings.append(prefix + f"请核对“{flag or common_flag[0]}”的适用条件与资料来源")
        if color_rules and (data.get("is_color_critical") or phrase_match(
                color_rules["triggers"], public + source + value["lighting_and_texture"])):
            color = meta.get("视觉还原要求", "") + " " + visual
            if not phrase_match(color_rules["light_references"], re.sub(r"\s+", "", color).replace("k", "K")):
                errors.append(prefix + "缺少色准镜白光参考或校色说明")
            if not phrase_match(color_rules["calibration_references"], color):
                warnings.append(prefix + "请补充样色核对方法")
    if total != target or cursor != target:
        errors.append(f"累计 {total} 秒，终点 {cursor} 秒，要求 {target} 秒")
    return dict(passed=not errors, industry=industry, shot_count=len(shots),
                sum_duration_sec=float(total), errors=errors, warnings=warnings)


def check_kit():
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise ValueError("整包检查需要 jsonschema 4.18+") from exc
    schemas = {}
    for name in ("industry", "template", "style"):
        spec = json.loads((ROOT / "schemas" / (name + ".schema.json")).read_text(encoding="utf-8"))
        schemas[name] = spec
        schemas.update(spec.get("$defs", {}))
    for spec in schemas.values():
        Draft202012Validator.check_schema(spec)
    errors, warnings = [], []
    stats = dict(industries=0, structures=0, styles=0, templates=0, shots=0, examples=0)

    def issue(path, text):
        errors.append(f"{path.relative_to(ROOT)} {text}")

    def check(path, name, value):
        problems = list(Draft202012Validator(schemas[name]).iter_errors(value))
        for problem in problems:
            issue(path, f"{problem.json_path} {problem.message}")
        return not problems

    structures = assets(ROOT / "structures", "structure_id")
    for path, value in structures.values():
        stats["structures"] += 1
        if check(path, "structure", value):
            beats = value["beats"]
            if sum(number(b["duration_ratio"]) for b in beats) != 1:
                issue(path, "段落比例之和必须等于 1")
            if len(set(b["role"] for b in beats)) != len(beats):
                issue(path, "段落编号重复")

    def styles(folder):
        values = assets(folder, "style_id")
        for path, value in values.values():
            stats["styles"] += 1
            check(path, "style", value)
        return values

    common = styles(ROOT / "styles")
    for key, entry in catalogs().items():
        if entry["industry_id"] != key:
            continue
        folder, entry, rules = resolve(key)
        stats["industries"] += 1
        if not check(folder / "industry.yaml", "industry", entry):
            continue
        if not check(folder / "rules.yaml", "rules", rules):
            continue
        limit = number(rules["max_chars_per_sec"])
        if number(entry["defaults"]["voiceover_chars_per_sec"]) > limit:
            issue(folder, "默认语速高于行业上限")
        available = {**common, **styles(folder / "styles")}
        for sid in entry["recommended_structures"]:
            if sid not in structures:
                issue(folder, "未知结构 " + sid)
        for sid in entry["recommended_styles"]:
            if sid not in available:
                issue(folder, "未知风格 " + sid)
        for path, t in assets(folder / "templates", "template_id").values():
            stats["templates"] += 1
            if not check(path, "template", t):
                continue
            if t["industry"] != key:
                issue(path, "模板行业不匹配")
            rates = [limit]
            for sid in t["recommended_styles"]:
                if sid not in available:
                    issue(path, "风格不存在 " + sid)
                else:
                    rates.append(number(available[sid][1]["voice_chars_per_sec"]))
            if "structure_id" in t:
                sid = t["structure_id"]
                if sid not in structures:
                    issue(path, "结构不存在 " + sid)
                else:
                    expected = [b["role"] for b in structures[sid][1]["beats"]]
                    actual = []
                    for shot in t["shots"]:
                        if not actual or shot.get("beat") != actual[-1]:
                            actual.append(shot.get("beat"))
                    if expected != actual:
                        issue(path, f"叙事顺序应为 {expected}")
            cursor = D(0)
            for seq, shot in enumerate(t["shots"], 1):
                stats["shots"] += 1
                length = number(shot["duration_sec"])
                interval = re.fullmatch(RANGE, shot["time_range"])
                if (shot["shot_id"] != seq or not interval or number(interval[1]) != cursor
                        or number(interval[2]) != cursor + length):
                    issue(path, f"镜头 {seq} 镜号、时码或长度不一致")
                if shot["vo_max_chars"] > int(length * min(rates)):
                    issue(path, f"镜头 {seq} 口播预算超出推荐风格或行业上限")
                cursor += length
            if cursor != number(t["total_duration_sec"]):
                issue(path, "总时长不符")
        if entry.get("demo_example") and not (folder / entry["demo_example"]).is_file():
            issue(folder, "示例路径无效")
        for path in sorted((folder / "examples").glob("*.md")):
            stats["examples"] += 1
            report = validate_director_script(read_markdown(path.read_text(encoding="utf-8-sig")), key)
            for error in report["errors"]:
                issue(path, error)
            warnings.extend(f"{path.name} {w}" for w in report["warnings"])
    for path in ROOT.rglob("*.md"):
        for target in re.findall(r"\]\(([^)\n]+)\)", path.read_text(encoding="utf-8-sig")):
            if not target.startswith(("https:", "http:", "#")) and not (path.parent / target).exists():
                issue(path, "链接失效 " + target)
    if not stats["industries"]:
        errors.append("缺少启用的行业")
    return dict(passed=not errors, counts=stats, errors=errors, warnings=warnings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--input", type=Path, help="导演剧本 Markdown 或分镜 JSON")
    group.add_argument("--demo", action="store_true", help="检查指定行业样稿")
    group.add_argument("--check-kit", action="store_true", help="检查全部资产和样稿")
    group.add_argument("--list", action="store_true", help="列出已发现的行业、模板、结构和风格")
    parser.add_argument("--industry", help="使用 --list 查看已启用行业")
    parser.add_argument("--manifest", type=Path, help="逐行列出真实素材编号")
    args = parser.parse_args()
    try:
        if args.list:
            report = inventory()
        elif args.check_kit:
            report = check_kit()
        else:
            folder, entry, _ = resolve(args.industry)
            path = args.input
            if args.demo:
                if not entry.get("demo_example"):
                    raise ValueError("本行业未配置样稿，请用 --input 指定")
                path = folder / entry["demo_example"]
            text = path.read_text(encoding="utf-8-sig")
            data = json.loads(text, parse_float=D) if path.suffix.lower() == ".json" else read_markdown(text)
            manifest = None
            if args.manifest:
                lines = args.manifest.read_text(encoding="utf-8-sig").splitlines()
                manifest = {v.strip().strip("[]") for v in lines if v.strip()}
                if not manifest or not all(ID.fullmatch("[" + ref + "]") for ref in manifest):
                    raise ValueError("外部清单应逐行填写素材编号")
            report = validate_director_script(data, entry["industry_id"], manifest)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation, yaml.YAMLError) as exc:
        print(f"输入错误：{exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("passed", True) else 1


if __name__ == "__main__":
    sys.exit(main())
