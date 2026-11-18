# -*- coding: utf-8 -*-
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ElementTree
from pathlib import Path


LANGUAGE_CODES = [
    "zh-Hans",
    "zh-Hant-HK",
    "zh-Hant-TW",
    "en",
    "fr",
    "es",
    "ja",
    "ko",
    "ru",
    "ar",
]
LANGUAGE_CODE_DEFAULT = "zh-Hans"
ANDROID_CHANGELOG_ALIASES = {
    "zh-Hans": ["zh", "zh-Hans"],
    "zh-Hant-HK": ["zh-rHK", "zh-Hant-HK"],
    "zh-Hant-TW": ["zh-rTW", "zh-Hant-TW"],
}
ANDROID_STRING_DIRECTORIES = {
    "zh-Hans": "values-zh",
    "zh-Hant-HK": "values-zh-rHK",
    "zh-Hant-TW": "values-zh-rTW",
    "en": "values-en",
    "fr": "values-fr",
    "es": "values-es",
    "ja": "values-ja",
    "ko": "values-ko",
    "ru": "values-ru",
    "ar": "values-ar",
}
CHANGELOG_CATEGORIES = ["hint", "feature", "fix", "improvement", "dependency"]
LOCALIZED_ANDROID_KEYS = {"plugin_description", "plugin_instruction"}
DEFAULT_ANDROID_KEYS = LOCALIZED_ANDROID_KEYS
PLACEHOLDER_MARKERS = (
    "TODO_TRANSLATION",
    "TRANSLATION_PENDING",
    "MACHINE_TRANSLATION_PLACEHOLDER",
)
# The plugin-center instruction (app/src/main/res/raw*/plugin_instruction.md) is rendered from
# .readme/template_plugin_instruction.md with the instruction_* keys only
# (D:/idea-projects/AUTOJS6_PLUGIN_INSTRUCTION_AGENTS.md).
ANDROID_INSTRUCTION_DIRECTORIES = {
    "zh-Hans": "raw-zh",
    "zh-Hant-HK": "raw-zh-rHK",
    "zh-Hant-TW": "raw-zh-rTW",
    "en": "raw-en",
    "fr": "raw-fr",
    "es": "raw-es",
    "ja": "raw-ja",
    "ko": "raw-ko",
    "ru": "raw-ru",
    "ar": "raw-ar",
}
ANDROID_INSTRUCTION_DEFAULT_LANGUAGE = "en"

# Plugin-center instruction copy lives in its own keys and never borrows README fields.
INSTRUCTION_KEY_PREFIX = "instruction_"
INSTRUCTION_LIST_KEYS = [
    "instruction_start_steps",
    "instruction_features",
    "instruction_script_notes",
    "instruction_requirements",
]
INSTRUCTION_FAQ_KEY = "instruction_faq"
INSTRUCTION_REQUIRED_KEYS = [
    "instruction_p_what",
    "instruction_h3_start",
    "instruction_start_steps",
    "instruction_h3_requirements",
    "instruction_requirements",
]


class MarkdownGenerationError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise MarkdownGenerationError(message)


def reject_duplicate_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def validate_no_fullwidth_symbols(path: Path, text: str) -> None:
    for line_number, line in enumerate(text.splitlines(), start=1):
        for column_number, char in enumerate(line, start=1):
            category = unicodedata.category(char)
            width = unicodedata.east_asian_width(char)
            if width in {"F", "W"} and category[0] in {"P", "S", "Z"}:
                raise MarkdownGenerationError(
                    f"Fullwidth symbol {char!r} at {path}:{line_number}:{column_number}"
                )


def load_json(path: Path) -> dict[str, object]:
    require(path.is_file() and not path.is_symlink(), f"Missing regular JSON source: {path}")
    text = path.read_text(encoding="utf-8")
    validate_no_fullwidth_symbols(path, text)
    for marker in PLACEHOLDER_MARKERS:
        require(marker.lower() not in text.lower(), f"Translation placeholder in {path}: {marker}")
    try:
        value = json.loads(text, object_pairs_hook=reject_duplicate_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MarkdownGenerationError(f"Invalid UTF-8 JSON: {path}") from error
    require(isinstance(value, dict), f"JSON source must contain an object: {path}")
    return value


def render_template(text: str, values: dict[str, object]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1).strip()
        require(key in values, f"Missing template value: {key}")
        return str(values[key])

    return re.sub(r"\{\{\s*([A-Za-z0-9_$.-]+)\s*\}\}", replace, text)


def render_dynamic(value: object, values: dict[str, object]) -> object:
    if isinstance(value, dict):
        return {key: render_dynamic(item, values) for key, item in value.items()}
    if isinstance(value, list):
        return [render_dynamic(item, values) for item in value]
    if isinstance(value, str):
        return render_template(value, values)
    return value


def bullet_list(value: object) -> str:
    require(isinstance(value, list) and all(isinstance(item, str) for item in value), "Invalid list")
    return "\n".join(f"- {item}" for item in value)


def numbered_list(value: object) -> str:
    require(isinstance(value, list) and all(isinstance(item, str) for item in value), "Invalid list")
    return "\n".join(f"{index}. {item}" for index, item in enumerate(value, start=1))


def markdown_link(label: str, url: str) -> str:
    return f"[{label}]({url})"


def read_properties(path: Path) -> dict[str, str]:
    properties: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        require(key.strip() not in properties, f"Duplicate property in {path}: {key.strip()}")
        properties[key.strip()] = value.strip()
    return properties


def version_label(root: Path) -> str:
    version_name = read_properties(root / "version.properties").get("VERSION_NAME")
    require(bool(version_name), "VERSION_NAME is missing from version.properties")
    assert version_name is not None
    return version_name if version_name.startswith("v") else f"v{version_name}"


def validate_key_parity(items: dict[str, dict[str, object]], kind: str) -> None:
    base_keys = set(items[LANGUAGE_CODE_DEFAULT])
    for code, item in items.items():
        keys = set(item)
        require(
            keys == base_keys,
            f"{kind} key mismatch for {code}: "
            f"missing={sorted(base_keys - keys)}, extra={sorted(keys - base_keys)}",
        )


def validate_collection_shapes(items: dict[str, dict[str, object]], kind: str) -> None:
    base_item = items[LANGUAGE_CODE_DEFAULT]
    for code, item in items.items():
        for key, base_value in base_item.items():
            value = item[key]
            require(
                type(value) is type(base_value),
                f"{kind} type mismatch for {code}.{key}: "
                f"expected={type(base_value).__name__}, got={type(value).__name__}",
            )
            if isinstance(base_value, list):
                require(
                    len(value) == len(base_value),
                    f"{kind} list length mismatch for {code}.{key}: "
                    f"expected={len(base_value)}, got={len(value)}",
                )


def validate_instruction_language(code: str, content: dict[str, object]) -> None:
    for key in INSTRUCTION_REQUIRED_KEYS:
        require(key in content, f"Instruction language {code!r} is missing {key!r}")
    for key, value in content.items():
        if not key.startswith(INSTRUCTION_KEY_PREFIX):
            continue
        if key in INSTRUCTION_LIST_KEYS:
            require(isinstance(value, list) and value, f"Instruction {code!r} field {key!r} must be a non-empty list")
            for item in value:
                require(isinstance(item, str) and item, f"Instruction {code!r} field {key!r} must contain non-empty strings only")
        elif key == INSTRUCTION_FAQ_KEY:
            require(isinstance(value, list) and value, f"Instruction {code!r} field {key!r} must be a non-empty list")
            for index, item in enumerate(value):
                require(
                    isinstance(item, dict) and set(item) == {"q", "a"} and all(isinstance(text, str) and text for text in item.values()),
                    f"Instruction {code!r} {key}[{index}] must be an object with non-empty 'q' and 'a'",
                )
        else:
            require(isinstance(value, str) and value, f"Instruction {code!r} field {key!r} must be non-empty text")
        # UI names are quoted with ASCII double quotes; an odd count means a quote was swallowed on the way in.
        texts = [value] if isinstance(value, str) else [
            text for item in value for text in (item.values() if isinstance(item, dict) else [item])
        ]
        for text in texts:
            require(text.count('"') % 2 == 0, f"Instruction {code!r} field {key!r} has an unpaired double quote: {text[:60]!r}")


def validate_changelog_shapes(changelogs: dict[str, dict[str, object]]) -> None:
    base_data = changelogs[LANGUAGE_CODE_DEFAULT]["$data"]
    require(isinstance(base_data, dict), "Default changelog $data must be an object")
    base_versions = list(base_data)
    allowed_keys = {"released_date", *CHANGELOG_CATEGORIES}
    for code, changelog in changelogs.items():
        data = changelog["$data"]
        require(isinstance(data, dict), f"Changelog $data must be an object: {code}")
        require(list(data) == base_versions, f"Changelog version mismatch for {code}")
        for release_version, base_release_value in base_data.items():
            release_value = data[release_version]
            require(
                isinstance(base_release_value, dict) and isinstance(release_value, dict),
                f"Invalid changelog release object: {code}.{release_version}",
            )
            require(
                set(release_value) <= allowed_keys,
                f"Unknown changelog fields for {code}.{release_version}: "
                f"{sorted(set(release_value) - allowed_keys)}",
            )
            require(
                set(release_value) == set(base_release_value),
                f"Changelog shape mismatch for {code}.{release_version}",
            )
            for key, base_value in base_release_value.items():
                value = release_value[key]
                require(
                    type(value) is type(base_value),
                    f"Changelog type mismatch for {code}.{release_version}.{key}",
                )
                if isinstance(base_value, list):
                    require(
                        len(value) == len(base_value),
                        f"Changelog list length mismatch for {code}.{release_version}.{key}",
                    )


def load_languages(
    root: Path,
) -> tuple[dict[str, dict[str, object]], dict[str, dict[str, object]]]:
    readme_dir = root / ".readme"
    changelog_dir = root / ".changelog"
    common = load_json(readme_dir / "common.json")
    raw_languages = {
        code: load_json(readme_dir / f"lang_{code}.json") for code in LANGUAGE_CODES
    }
    raw_changelogs = {
        code: load_json(changelog_dir / f"lang_{code}.json") for code in LANGUAGE_CODES
    }
    validate_key_parity(raw_languages, "README")
    validate_key_parity(raw_changelogs, "changelog")
    validate_collection_shapes(raw_languages, "README")
    for code in LANGUAGE_CODES:
        validate_instruction_language(code, raw_languages[code])
    validate_collection_shapes(raw_changelogs, "changelog")
    validate_changelog_shapes(raw_changelogs)

    current_version = version_label(root)
    base_data = raw_changelogs[LANGUAGE_CODE_DEFAULT]["$data"]
    assert isinstance(base_data, dict)
    require(
        list(base_data)[:1] in ([current_version], [re.match(r"v\d+\.\d+\.\d+", current_version).group(0)]),
        f"Latest changelog version must be {current_version!r}",
    )

    languages: dict[str, dict[str, object]] = {}
    changelogs: dict[str, dict[str, object]] = {}
    for code in LANGUAGE_CODES:
        merged_language = {**common, **raw_languages[code]}
        merged_language["version_name"] = current_version.removeprefix("v")
        rendered_language = render_dynamic(merged_language, merged_language)
        assert isinstance(rendered_language, dict)
        languages[code] = rendered_language

        raw_changelog = raw_changelogs[code]
        changelog_values = {
            key: value for key, value in raw_changelog.items() if key != "$data"
        }
        rendered_values = render_dynamic(changelog_values, changelog_values)
        rendered_data = render_dynamic(raw_changelog["$data"], changelog_values)
        assert isinstance(rendered_values, dict) and isinstance(rendered_data, dict)
        changelogs[code] = {"values": rendered_values, "data": rendered_data}
    return languages, changelogs


def format_changelog_items(changelog: dict[str, object], limit: int | None = None) -> str:
    values = changelog["values"]
    data = changelog["data"]
    assert isinstance(values, dict) and isinstance(data, dict)
    chunks: list[str] = []
    for index, (release_version, item_value) in enumerate(data.items()):
        if limit is not None and index >= limit:
            break
        assert isinstance(item_value, dict)
        lines = [f"# {release_version}", "", f"###### {item_value['released_date']}", ""]
        for category in CHANGELOG_CATEGORIES:
            entries = item_value.get(category, [])
            assert isinstance(entries, list)
            for entry in entries:
                lines.append(f"* `{values[f'changelog_label_{category}']}` {entry}")
        chunks.append("\n".join(lines).rstrip())
    return "\n\n".join(chunks).rstrip() + "\n"


def build_language_list(
    target_code: str,
    languages: dict[str, dict[str, object]],
) -> str:
    target = languages[target_code]
    repo_url = str(target["repo_url"])
    lines: list[str] = []
    for code in LANGUAGE_CODES:
        content = languages[code]
        label = f"{content['$name']} [{code}]"
        if code == target_code:
            lines.append(f"- {label} # {content['text_current_lowercase']}")
        else:
            lines.append(
                f"- {markdown_link(label, f'{repo_url}/blob/master/.readme/README-{code}.md')}"
            )
    return "\n".join(lines)


def instruction_faq(items: list[dict[str, str]]) -> str:
    return "\n\n".join(f"**{item['q']}**\n\n{item['a']}" for item in items)


def build_instruction_values(code: str, languages: dict[str, dict[str, object]]) -> dict[str, object]:
    """Only instruction_* keys reach the instruction template, so it cannot borrow README copy."""
    values = {key: value for key, value in languages[code].items() if key.startswith(INSTRUCTION_KEY_PREFIX)}
    for key in INSTRUCTION_LIST_KEYS:
        if key in values:
            render = numbered_list if key == "instruction_start_steps" else bullet_list
            values[f"placeholder_{key}"] = render(values[key])
    if INSTRUCTION_FAQ_KEY in values:
        values[f"placeholder_{INSTRUCTION_FAQ_KEY}"] = instruction_faq(values[INSTRUCTION_FAQ_KEY])
    return values


def build_readme_values(
    root: Path,
    code: str,
    languages: dict[str, dict[str, object]],
    changelogs: dict[str, dict[str, object]],
) -> dict[str, object]:
    content = dict(languages[code])
    content["version_name"] = version_label(root).removeprefix("v")
    content["placeholder_ul_languages_all_supported"] = build_language_list(code, languages)
    for key in ("features", "limits", "build_variants"):
        content[f"placeholder_{key}"] = bullet_list(content[key])
    content["placeholder_latest_release_history"] = format_changelog_items(
        changelogs[code], limit=3
    ).rstrip()
    content["placeholder_read_more_in_changelog_md"] = markdown_link(
        "CHANGELOG.md",
        f"{content['repo_url']}/blob/master/app/src/main/assets/doc/CHANGELOG-{code}.md",
    )
    return content


def load_template(path: Path) -> str:
    require(path.is_file() and not path.is_symlink(), f"Missing regular template: {path}")
    text = path.read_text(encoding="utf-8")
    validate_no_fullwidth_symbols(path, text)
    for marker in PLACEHOLDER_MARKERS:
        require(marker.lower() not in text.lower(), f"Translation placeholder in {path}: {marker}")
    return text


def validate_localized_resources(root: Path) -> None:
    resource_root = root / "app/src/main/res"
    resource_paths = [resource_root / "values/strings.xml"] + [
        resource_root / ANDROID_STRING_DIRECTORIES[code] / "strings.xml"
        for code in LANGUAGE_CODES
    ]
    branding = ElementTree.parse(resource_root / "values/strings_donottranslate.xml").getroot()
    branding_values = {item.attrib.get("name"): item for item in branding.findall("string")}
    require(set(branding_values) == {"app_name", "plugin_author"}, "Invalid non-translatable branding inventory")
    require(all(item.attrib.get("translatable") == "false" for item in branding_values.values()), "Branding must not be translated")
    require(branding_values["app_name"].text == "Lua Runtime", "The application title must remain English")
    require(resource_paths[0].read_text(encoding="utf-8") == (resource_root / "values-en/strings.xml").read_text(encoding="utf-8"), "Default and explicit English strings differ")
    for index, path in enumerate(resource_paths):
        require(path.is_file() and not path.is_symlink(), f"Missing regular Android strings: {path}")
        text = path.read_text(encoding="utf-8")
        validate_no_fullwidth_symbols(path, text)
        try:
            root_element = ElementTree.fromstring(text)
        except ElementTree.ParseError as error:
            raise MarkdownGenerationError(f"Invalid Android strings XML: {path}") from error
        names = [element.attrib.get("name") for element in root_element.findall("string")]
        require(None not in names and len(names) == len(set(names)), f"Invalid string inventory: {path}")
        expected = DEFAULT_ANDROID_KEYS if index == 0 else LOCALIZED_ANDROID_KEYS
        require(set(names) == expected, f"Android string key mismatch for {path}")
        description = next(
            "".join(element.itertext())
            for element in root_element.findall("string")
            if element.attrib.get("name") == "plugin_description"
        )
        require(
            not description.rstrip().endswith((".", "!", "?")),
            f"plugin_description must not end with punctuation in {path}",
        )


def build_artifacts(root: Path) -> dict[Path, str]:
    root = root.resolve()
    require(LANGUAGE_CODE_DEFAULT in LANGUAGE_CODES, "Default language is not supported")
    require(len(LANGUAGE_CODES) == 10 and len(set(LANGUAGE_CODES)) == 10, "Language inventory drift")
    validate_localized_resources(root)
    languages, changelogs = load_languages(root)
    readme_template = load_template(root / ".readme/template_readme.md")
    changelog_template = load_template(root / ".changelog/template_changelog.md")
    instruction_template = load_template(root / ".readme/template_plugin_instruction.md")

    artifacts: dict[Path, str] = {}
    for code in LANGUAGE_CODES:
        readme_output = render_template(
            readme_template,
            build_readme_values(root, code, languages, changelogs),
        ).rstrip() + "\n"
        artifacts[Path(f".readme/README-{code}.md")] = readme_output
        if code == LANGUAGE_CODE_DEFAULT:
            artifacts[Path("README.md")] = readme_output

        changelog_values = dict(languages[code])
        changelog_values["placeholder_release_history"] = format_changelog_items(
            changelogs[code]
        ).rstrip()
        changelog_output = render_template(changelog_template, changelog_values).rstrip() + "\n"
        names = ANDROID_CHANGELOG_ALIASES.get(code, [code])
        for name in names:
            artifacts[Path(f"app/src/main/assets/doc/CHANGELOG-{name}.md")] = changelog_output
        if code == LANGUAGE_CODE_DEFAULT:
            artifacts[Path("app/src/main/assets/doc/CHANGELOG.md")] = changelog_output

        instruction_output = render_template(
            instruction_template,
            build_instruction_values(code, languages),
        ).rstrip() + "\n"
        artifacts[Path(f"app/src/main/res/{ANDROID_INSTRUCTION_DIRECTORIES[code]}/plugin_instruction.md")] = instruction_output
        if code == ANDROID_INSTRUCTION_DEFAULT_LANGUAGE:
            artifacts[Path("app/src/main/res/raw/plugin_instruction.md")] = instruction_output

    require(len(artifacts) == 36, f"Generated artifact inventory drift: {len(artifacts)}")
    return artifacts


def generated_inventory(root: Path) -> set[Path]:
    inventory = {
        path.relative_to(root)
        for path in (root / ".readme").glob("README-*.md")
        if path.is_file()
    }
    changelog_root = root / "app/src/main/assets/doc"
    if changelog_root.is_dir():
        inventory.update(
            path.relative_to(root)
            for path in changelog_root.glob("CHANGELOG*.md")
            if path.is_file()
        )
    if (root / "README.md").is_file():
        inventory.add(Path("README.md"))
    inventory.update(
        path.relative_to(root)
        for path in (root / "app/src/main/res").glob("raw*/plugin_instruction.md")
        if path.is_file()
    )
    return inventory


def write_or_check(root: Path, check: bool) -> int:
    root = root.resolve()
    artifacts = build_artifacts(root)
    expected_inventory = set(artifacts)
    actual_inventory = generated_inventory(root)
    if check:
        require(
            actual_inventory == expected_inventory,
            f"Generated output inventory drift: expected={sorted(map(str, expected_inventory))}, "
            f"actual={sorted(map(str, actual_inventory))}",
        )
    for relative, expected in artifacts.items():
        destination = root / relative
        if check:
            require(
                destination.is_file()
                and not destination.is_symlink()
                and destination.read_text(encoding="utf-8") == expected,
                f"Generated content drift: {relative}",
            )
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(expected, encoding="utf-8", newline="\n")
            print(f"Generated {relative.as_posix()}")
    return len(artifacts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the 10-language README, changelog and plugin-center instruction set")
    parser.add_argument("--check", action="store_true", help="Fail if generated Markdown has drifted")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)
    try:
        artifacts = write_or_check(args.root, args.check)
    except (MarkdownGenerationError, OSError) as error:
        print(f"MARKDOWN_ERROR {error}", file=sys.stderr)
        return 1
    mode = "check" if args.check else "write"
    print(f"MARKDOWN_OK languages={len(LANGUAGE_CODES)} artifacts={artifacts} mode={mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
