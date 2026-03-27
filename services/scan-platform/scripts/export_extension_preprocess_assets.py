from __future__ import annotations

import argparse
import json
import pickle
from datetime import UTC, datetime
from pathlib import Path

from gensim.models import Word2Vec


SPECIAL_TREE_TOKENS = [
    "external_script",
    "internal_script",
    "unknown_tag",
    "unknown_attr",
    "title_attr",
    "label_attr",
]

REPO_ROOT = Path(__file__).resolve().parents[3]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export SpecularNet preprocessing assets into a browser-friendly JSON bundle."
    )
    parser.add_argument(
        "--input-root",
        type=Path,
        default=REPO_ROOT / "packages" / "specularnet-assets",
        help="Directory containing tags/attrs pickles and Word2Vec model files.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "apps" / "firefox-extension" / "assets" / "specularnet_preprocess_assets.json",
        help="Path to the generated JSON bundle.",
    )
    return parser.parse_args()


def build_element_type_map(feat_vocabulary: list[str]) -> dict[str, int]:
    tags_document = [
        "html", "head", "title", "base", "link", "meta", "style", "noscript", "script", "template", "noindex",
    ]
    tags_sectioning = [
        "body", "article", "section", "nav", "aside", "header", "footer", "main", "h1", "h2", "h3", "h4", "h5", "h6", "hgroup", "address",
    ]
    tags_text = [
        "p", "pre", "blockquote", "ol", "ul", "li", "dl", "dt", "dd", "figure", "figcaption", "div", "center",
    ]
    tags_inline_text = [
        "a", "abbr", "b", "bdi", "bdo", "br", "cite", "code", "data", "dfn", "em", "i", "kbd", "mark", "q", "rp", "rt", "ruby", "s", "samp",
        "small", "span", "strong", "sub", "sup", "time", "u", "var", "wbr",
    ]
    tags_embedded = [
        "img", "image", "iframe", "embed", "object", "picture", "video", "audio", "track", "source", "map", "area", "canvas",
    ]
    tags_script = ["script", "noscript", "template"]
    tags_forms = [
        "form", "input", "textarea", "button", "select", "option", "optgroup", "label", "fieldset", "legend", "datalist", "output", "meter", "progress", "param",
    ]
    tags_table = ["table", "caption", "thead", "tbody", "tfoot", "tr", "th", "td", "col", "colgroup"]
    tags_graphic = [
        "svg", "animate", "animatetransform", "circle", "clippath", "defs", "desc", "ellipse", "filter", "g", "glyph", "line", "lineargradient",
        "mask", "path", "polygon", "polyline", "rect", "stop", "symbol", "text", "tspan", "use",
    ]
    tags_interactive = ["details", "summary", "dialog"]
    tags_others = [
        "font", "nobr", "cufon", "cufontext", "util-message", "f", "description", "del", "ins", "h:header", "h:section", "other", "yatag", "comment",
    ]

    elem_type_map: dict[str, int] = {}
    for elem in feat_vocabulary:
        if elem in {"external_script", "internal_script"}:
            elem_type_map[elem] = 5
        elif elem == "unknown_tag":
            elem_type_map[elem] = 10
        elif elem in {"unknown_attr", "title_attr", "label_attr"}:
            elem_type_map[elem] = 11
        elif elem in tags_document:
            elem_type_map[elem] = 0
        elif elem in tags_sectioning:
            elem_type_map[elem] = 1
        elif elem in tags_text:
            elem_type_map[elem] = 2
        elif elem in tags_inline_text:
            elem_type_map[elem] = 3
        elif elem in tags_embedded:
            elem_type_map[elem] = 4
        elif elem in tags_script:
            elem_type_map[elem] = 5
        elif elem in tags_forms:
            elem_type_map[elem] = 6
        elif elem in tags_table:
            elem_type_map[elem] = 7
        elif elem in tags_graphic:
            elem_type_map[elem] = 8
        elif elem in tags_interactive:
            elem_type_map[elem] = 9
        elif elem in tags_others:
            elem_type_map[elem] = 10
        else:
            elem_type_map[elem] = 11
    return elem_type_map


def describe_source_root(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def main() -> None:
    args = parse_args()
    input_root = args.input_root.resolve()
    output_path = args.output.resolve()

    with (input_root / "tags_html.pickle").open("rb") as handle:
        tags = pickle.load(handle)
    with (input_root / "attributes_html.pickle").open("rb") as handle:
        attrs = pickle.load(handle)

    word2vec_tree = Word2Vec.load(str(input_root / "word2vec_dom_tree.model"))
    word2vec_domain = Word2Vec.load(str(input_root / "word2vec_domain_name.model"))

    feat_vocabulary = list(tags)
    feat_vocabulary.extend(SPECIAL_TREE_TOKENS + list(attrs))
    if "script" in feat_vocabulary:
        feat_vocabulary.remove("script")
    feat_vocabulary.sort()

    node_index_by_name: dict[str, int] = {}
    for index, name in enumerate(feat_vocabulary):
        node_index_by_name.setdefault(name, index)
    elem_type_by_name = build_element_type_map(feat_vocabulary)
    tree_embeddings = {
        name: [float(value) for value in word2vec_tree.wv[name].tolist()]
        for name in feat_vocabulary
        if name in word2vec_tree.wv
    }
    domain_embeddings = {
        name: [float(value) for value in word2vec_domain.wv[name].tolist()]
        for name in word2vec_domain.wv.key_to_index
    }

    payload = {
        "format_version": 1,
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "source_root": describe_source_root(input_root),
        "vector_size": int(word2vec_tree.vector_size),
        "dummy_node_index": len(feat_vocabulary),
        "known_tags": list(tags),
        "known_attrs": list(attrs),
        "special_tree_tokens": list(SPECIAL_TREE_TOKENS),
        "node_index_by_name": node_index_by_name,
        "elem_type_by_name": elem_type_by_name,
        "tree_embeddings": tree_embeddings,
        "domain_embeddings": domain_embeddings,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(output_path)


if __name__ == "__main__":
    main()
