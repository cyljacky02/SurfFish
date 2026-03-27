from __future__ import annotations

import argparse
from pathlib import Path

import boto3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Upload runtime scorer assets to S3.")
    parser.add_argument("--bucket", required=True, help="Destination S3 bucket.")
    parser.add_argument("--prefix", default="runtime-assets", help="S3 key prefix.")
    parser.add_argument("--profile", default=None, help="Optional AWS profile name.")
    parser.add_argument("--region", default="us-west-2", help="AWS region.")
    parser.add_argument("--model", required=True, type=Path, help="Path to the scorer checkpoint.")
    parser.add_argument("--word2vec-tree", required=True, type=Path, help="Path to word2vec_dom_tree.model.")
    parser.add_argument("--word2vec-domain", required=True, type=Path, help="Path to word2vec_domain_name.model.")
    parser.add_argument("--tags", required=True, type=Path, help="Path to tags_html.pickle.")
    parser.add_argument("--attrs", required=True, type=Path, help="Path to attributes_html.pickle.")
    return parser.parse_args()


def upload_file(s3, bucket: str, key: str, path: Path) -> None:
    if not path.exists():
        raise FileNotFoundError(path)
    s3.upload_file(str(path), bucket, key)
    print(f"Uploaded {path} -> s3://{bucket}/{key}")


def main() -> None:
    args = parse_args()
    session = (
        boto3.session.Session(profile_name=args.profile, region_name=args.region)
        if args.profile
        else boto3.session.Session(region_name=args.region)
    )
    s3 = session.client("s3")
    prefix = args.prefix.rstrip("/")
    upload_file(s3, args.bucket, f"{prefix}/scorer/epoch=4-step=6525.ckpt", args.model)
    upload_file(s3, args.bucket, f"{prefix}/data/Word2Vec_model/word2vec_dom_tree.model", args.word2vec_tree)
    upload_file(s3, args.bucket, f"{prefix}/data/Word2Vec_model/word2vec_domain_name.model", args.word2vec_domain)
    upload_file(s3, args.bucket, f"{prefix}/data/utility/tags_html.pickle", args.tags)
    upload_file(s3, args.bucket, f"{prefix}/data/utility/attributes_html.pickle", args.attrs)


if __name__ == "__main__":
    main()
