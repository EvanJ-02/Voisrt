import hashlib
import json
from pathlib import Path
from typing import Dict, Optional, Union


def compute_file_hash(file_path: Union[str, Path], algorithm: str = "sha256") -> str:
    """
    计算文件的哈希值。

    Args:
        file_path: 文件路径
        algorithm: 哈希算法，支持 'md5', 'sha256', 'sha1'，默认为 'sha256'

    Returns:
        十六进制字符串表示的哈希值

    Raises:
        ValueError: 不支持的算法
        FileNotFoundError: 文件不存在
    """
    if algorithm not in hashlib.algorithms_available:
        raise ValueError(f"不支持的哈希算法: {algorithm}")

    file_path = Path(file_path)
    if not file_path.is_file():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    hash_func = hashlib.new(algorithm)
    with open(file_path, "rb") as f:
        # 分块读取大文件，避免内存溢出
        for chunk in iter(lambda: f.read(8192), b""):
            hash_func.update(chunk)
    return hash_func.hexdigest()


def verify_file_hash(
    file_path: Union[str, Path],
    expected_hash: str,
    algorithm: str = "sha256"
) -> bool:
    """
    验证文件的哈希值与预期值是否匹配。

    Args:
        file_path: 文件路径
        expected_hash: 预期的哈希值（十六进制字符串）
        algorithm: 哈希算法，默认为 'sha256'

    Returns:
        匹配返回 True，否则返回 False
    """
    try:
        actual_hash = compute_file_hash(file_path, algorithm)
        return actual_hash.lower() == expected_hash.lower()
    except Exception:
        return False


def load_hash_manifest(manifest_path: Union[str, Path]) -> Dict[str, Any]:
    """
    从 JSON 清单文件加载预期的哈希值（支持新旧格式）。

    Args:
        manifest_path: 清单文件路径

    Returns:
        字典，键为文件相对路径，值为哈希值字符串或包含哈希值等元数据的字典

    Raises:
        FileNotFoundError: 清单文件不存在
        json.JSONDecodeError: JSON 解析错误
    """
    manifest_path = Path(manifest_path)
    if not manifest_path.is_file():
        raise FileNotFoundError(f"清单文件不存在: {manifest_path}")

    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError("清单文件格式错误：应为字典")

    return data


def verify_model_directory(
    model_dir: Union[str, Path],
    manifest_path: Optional[Union[str, Path]] = None,
    algorithm: str = "sha256"
) -> Dict[str, bool]:
    """
    验证模型目录下所有文件的完整性。

    Args:
        model_dir: 模型目录路径
        manifest_path: 清单文件路径。如果为 None，则尝试在 model_dir 下查找 'hashes.json'
        algorithm: 哈希算法，默认为 'sha256'

    Returns:
        字典，键为文件相对路径，值为验证结果（True/False）
    """
    model_dir = Path(model_dir)
    if not model_dir.is_dir():
        raise NotADirectoryError(f"模型目录不存在: {model_dir}")

    if manifest_path is None:
        manifest_path = model_dir / "hashes.json"
    else:
        manifest_path = Path(manifest_path)

    try:
        expected_hashes = load_hash_manifest(manifest_path)
    except FileNotFoundError:
        # 没有清单文件，返回空结果
        return {}

    results = {}
    for rel_path, expected_data in expected_hashes.items():
        file_path = model_dir / rel_path
        if not file_path.is_file():
            results[rel_path] = False
            continue
            
        # 处理新旧两种格式
        if isinstance(expected_data, dict):
            # 新格式：包含hash、size等字段的字典
            expected_hash = expected_data.get("hash")
            expected_size = expected_data.get("size")
            algorithm_from_manifest = expected_data.get("algorithm", algorithm)
            
            if expected_hash is None:
                results[rel_path] = False
                continue
                
            # 可选：验证文件大小
            size_valid = True
            if expected_size is not None:
                actual_size = file_path.stat().st_size
                size_valid = actual_size == expected_size
            
            # 验证哈希值
            hash_valid = verify_file_hash(file_path, expected_hash, algorithm_from_manifest)
            results[rel_path] = hash_valid and size_valid
        else:
            # 旧格式：直接是哈希字符串
            results[rel_path] = verify_file_hash(file_path, expected_data, algorithm)

    return results


def create_hash_manifest(
    model_dir: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    algorithm: str = "sha256"
) -> Dict[str, Dict[str, Any]]:
    """
    为模型目录创建哈希清单（包含文件大小等元数据）。

    Args:
        model_dir: 模型目录路径
        output_path: 输出清单文件路径。如果为 None，则输出到 model_dir / 'hashes.json'
        algorithm: 哈希算法，默认为 'sha256'

    Returns:
        字典，键为文件相对路径，值为包含哈希值、文件大小等元数据的字典
    """
    model_dir = Path(model_dir)
    if not model_dir.is_dir():
        raise NotADirectoryError(f"模型目录不存在: {model_dir}")

    if output_path is None:
        output_path = model_dir / "hashes.json"
    else:
        output_path = Path(output_path)

    hashes = {}
    for file_path in model_dir.rglob("*"):
        if file_path.is_file():
            rel_path = file_path.relative_to(model_dir)
            try:
                hash_value = compute_file_hash(file_path, algorithm)
                file_size = file_path.stat().st_size
                hashes[str(rel_path)] = {
                    "hash": hash_value,
                    "size": file_size,
                    "algorithm": algorithm,
                    "modified_time": file_path.stat().st_mtime
                }
            except Exception as e:
                # 记录错误，跳过该文件
                print(f"计算文件哈希失败 {rel_path}: {e}")

    # 保存到 JSON 文件
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(hashes, f, indent=2, ensure_ascii=False)

    return hashes


if __name__ == "__main__":
    # 测试功能
    import tempfile
    import os

    # 创建测试文件
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test.txt"
        test_file.write_text("Hello, World!", encoding="utf-8")

        # 计算哈希
        md5_hash = compute_file_hash(test_file, "md5")
        print(f"MD5 哈希: {md5_hash}")
        # 已知的 "Hello, World!" 的 MD5
        expected_md5 = "65a8e27d8879283831b664bd8b7f0ad4"
        print(f"验证结果: {verify_file_hash(test_file, expected_md5)}")

        # 测试清单功能
        model_dir = Path(tmpdir) / "model"
        model_dir.mkdir()
        (model_dir / "file1.bin").write_bytes(b"data1")
        (model_dir / "file2.bin").write_bytes(b"data2")

        manifest = create_hash_manifest(model_dir)
        print(f"创建的清单: {manifest}")

        results = verify_model_directory(model_dir)
        print(f"验证结果: {results}")