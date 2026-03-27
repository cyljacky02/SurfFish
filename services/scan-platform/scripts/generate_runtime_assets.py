from __future__ import annotations

import argparse
import pickle
from pathlib import Path

from gensim.models import Word2Vec


HTML_TAGS = [
    "html", "head", "title", "base", "link", "meta", "style", "noscript", "script", "template",
    "body", "article", "section", "nav", "aside", "header", "footer", "main",
    "h1", "h2", "h3", "h4", "h5", "h6", "address",
    "p", "pre", "blockquote", "ol", "ul", "li", "dl", "dt", "dd", "figure", "figcaption", "div", "center",
    "a", "abbr", "b", "bdi", "bdo", "br", "cite", "code", "data", "dfn", "em", "i", "kbd", "mark", "q",
    "rp", "rt", "ruby", "s", "samp", "small", "span", "strong", "sub", "sup", "time", "u", "var", "wbr",
    "img", "image", "iframe", "embed", "object", "picture", "video", "audio", "track", "source", "map", "area", "canvas",
    "form", "input", "textarea", "button", "select", "option", "optgroup", "label", "fieldset", "legend", "datalist", "output",
    "meter", "progress", "param",
    "table", "caption", "thead", "tbody", "tfoot", "tr", "th", "td", "col", "colgroup",
    "svg", "circle", "path", "rect", "text", "g", "line", "polygon", "polyline",
    "details", "summary", "dialog", "font", "comment",
]
HTML_ATTRS = [
    "id", "class", "href", "src", "alt", "title", "name", "type", "placeholder", "value",
    "action", "method", "style", "role", "rel", "target", "width", "height", "content",
    "aria-label", "aria-hidden", "aria-describedby", "tabindex", "data-testid", "autocomplete",
]
DOMAIN_CHARSET = list("abcdefghijklmnopqrstuvwxyz0123456789-.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate placeholder runtime assets for DOM scorer bootstrap.")
    parser.add_argument("--output-root", type=Path, required=True, help="Root directory to write runtime assets into.")
    parser.add_argument("--vector-size", type=int, default=32, help="Embedding size; must match model expectations.")
    return parser.parse_args()


def build_tree_model(output_path: Path, vector_size: int) -> None:
    tree_tokens = sorted(set(HTML_TAGS + HTML_ATTRS + ["external_script", "internal_script", "unknown_tag", "unknown_attr", "title_attr", "label_attr"]))
    sentences: list[list[str]] = []
    for token in tree_tokens:
        sentences.append([token] * 4)
    for i in range(len(tree_tokens) - 4):
        sentences.append(tree_tokens[i : i + 5])
    Word2Vec(sentences=sentences, vector_size=vector_size, min_count=1, workers=1, epochs=50, sg=1).save(str(output_path))


def build_domain_model(output_path: Path, vector_size: int) -> None:
    samples = ["secure-login", "example.com", "banking-portal", "verify-account", "signin", "payment-checkout"]
    sentences: list[list[str]] = [[char] * 8 for char in DOMAIN_CHARSET]
    sentences.extend(list(sample) for sample in samples)
    Word2Vec(sentences=sentences, vector_size=vector_size, min_count=1, workers=1, epochs=80, sg=1).save(str(output_path))


def main() -> None:
    args = parse_args()
    root = args.output_root.resolve()
    word2vec_root = root / "data" / "Word2Vec_model"
    utility_root = root / "data" / "utility"
    scorer_root = root / "scorer"
    word2vec_root.mkdir(parents=True, exist_ok=True)
    utility_root.mkdir(parents=True, exist_ok=True)
    scorer_root.mkdir(parents=True, exist_ok=True)

    with open(utility_root / "tags_html.pickle", "wb") as file:
        pickle.dump(HTML_TAGS, file)
    with open(utility_root / "attributes_html.pickle", "wb") as file:
        pickle.dump(HTML_ATTRS, file)

    build_tree_model(word2vec_root / "word2vec_dom_tree.model", args.vector_size)
    build_domain_model(word2vec_root / "word2vec_domain_name.model", args.vector_size)
    print(root)


if __name__ == "__main__":
    main()
