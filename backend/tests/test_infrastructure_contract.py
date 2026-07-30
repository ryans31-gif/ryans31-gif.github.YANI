"""Static security checks for the reviewable AWS infrastructure contract."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TERRAFORM = ROOT / "deploy" / "terraform" / "main.tf"


def test_terraform_contract_requires_private_database_and_encrypted_storage() -> None:
    content = TERRAFORM.read_text(encoding="utf-8")
    assert "publicly_accessible" in content and "= false" in content
    assert "storage_encrypted" in content and "= true" in content
    assert "sse_algorithm" in content and '"aws:kms"' in content
    assert "aws_kms_key" in content
    assert "aws_s3_bucket_public_access_block" in content
    assert 'image_tag_mutability = "IMMUTABLE"' in content
    assert "user" in content and '"1000"' in content
    assert "retention" in content


def test_terraform_contract_does_not_contain_credentials_or_state_paths() -> None:
    content = TERRAFORM.read_text(encoding="utf-8").lower()
    assert "aws_access_key_id" not in content
    assert "aws_secret_access_key" not in content
    assert "terraform.tfstate" not in content
    assert 'password = "' not in content
