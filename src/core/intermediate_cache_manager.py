import json
import logging
import time
import hashlib
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Union
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta


@dataclass
class CacheKey:
    """缓存键定义"""
    audio_path: str           # 音频文件路径
    source_lang: str          # 源语言代码
    target_lang: str          # 目标语言代码（"source" 表示原语言，"en" 表示英语，其他为目标语言）
    model_type: str           # 模型类型
    compute_precision: str    # 计算精度
    
    def to_string(self) -> str:
        """转换为字符串表示（用于哈希）"""
        return f"{self.audio_path}|{self.source_lang}|{self.target_lang}|{self.model_type}|{self.compute_precision}"
    
    def to_hash(self) -> str:
        """生成哈希值"""
        key_str = self.to_string()
        return hashlib.md5(key_str.encode()).hexdigest()


@dataclass
class CacheEntry:
    """缓存条目"""
    key: CacheKey
    data: Dict[str, Any]
    timestamp: float          # 创建时间戳
    last_access: float        # 最后访问时间戳
    access_count: int         # 访问次数
    persisted: bool           # 是否已持久化到文件
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于序列化）"""
        return {
            "key": asdict(self.key),
            "data": self.data,
            "timestamp": self.timestamp,
            "last_access": self.last_access,
            "access_count": self.access_count,
            "persisted": self.persisted
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CacheEntry":
        """从字典创建"""
        key_dict = data.get("key", {})
        key = CacheKey(
            audio_path=key_dict.get("audio_path", ""),
            source_lang=key_dict.get("source_lang", ""),
            target_lang=key_dict.get("target_lang", ""),
            model_type=key_dict.get("model_type", ""),
            compute_precision=key_dict.get("compute_precision", "")
        )
        return cls(
            key=key,
            data=data.get("data", {}),
            timestamp=data.get("timestamp", time.time()),
            last_access=data.get("last_access", time.time()),
            access_count=data.get("access_count", 0),
            persisted=data.get("persisted", False)
        )


class IntermediateCacheManager:
    """
    中间缓存管理器，负责缓存转写和翻译的中间结果。
    
    缓存策略：
    1. 优先使用内存缓存（快速访问）
    2. 异常时自动持久化到临时 JSON 文件
    3. 正常流程结束后自动清理，异常时保留
    
    缓存内容：
    - 原语言 segments
    - 英语 segments
    - 检测到的语言信息
    - 音频时长等元数据
    """
    
    def __init__(self, max_memory_entries: int = 100, file_cache_dir: Optional[Path] = None):
        """
        初始化缓存管理器。
        
        Args:
            max_memory_entries: 内存缓存最大条目数
            file_cache_dir: 文件缓存目录，如果为 None 则使用临时目录
        """
        self.memory_cache: Dict[str, CacheEntry] = {}
        self.max_memory_entries = max_memory_entries
        self.file_cache_dir = file_cache_dir or Path(tempfile.gettempdir()) / "voisrt_cache"
        self.file_cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.lock = threading.RLock()
        self.logger = logging.getLogger("voisrt.cache_manager")
        
        self._cleanup_interval = 3600  # 清理间隔（秒）
        self._last_cleanup = time.time()
        
        # 改为按需加载，不初始化时全量加载到内存
        # 只执行一次过期文件清理，移除损坏或过期的缓存文件
        self._cleanup_expired_files_on_init()
        
        self.logger.info(f"缓存管理器初始化完成，文件缓存目录: {self.file_cache_dir}")
        self.logger.info(f"当前内存缓存条目: {len(self.memory_cache)}")
    
    def _get_cache_file_path(self, cache_key: CacheKey) -> Path:
        """获取缓存文件路径"""
        filename = f"{cache_key.to_hash()}.json"
        return self.file_cache_dir / filename
    
    def _load_persisted_entries(self) -> None:
        """从文件缓存加载持久化的条目（已弃用，保留用于兼容性）"""
        self.logger.warning("_load_persisted_entries 已弃用，改为按需加载模式")
        # 不再执行全量加载，只清理过期文件
        self._cleanup_expired_files_on_init()
    
    def _cleanup_expired_files_on_init(self) -> None:
        """初始化时清理过期和损坏的缓存文件（不加载到内存）"""
        try:
            cache_files = list(self.file_cache_dir.glob("*.json"))
            cleaned_count = 0
            
            for cache_file in cache_files:
                try:
                    # 检查文件是否过期（基于文件修改时间，避免读取内容）
                    file_mtime = cache_file.stat().st_mtime
                    if time.time() - file_mtime > 7 * 24 * 3600:
                        cache_file.unlink(missing_ok=True)
                        self.logger.debug(f"清理过期缓存文件: {cache_file.name}")
                        cleaned_count += 1
                        continue
                    
                    # 快速检查文件是否损坏（尝试解析JSON）
                    with open(cache_file, "r", encoding="utf-8") as f:
                        json.load(f)  # 仅验证JSON格式，不加载到内存
                        
                except (json.JSONDecodeError, OSError) as e:
                    # 文件损坏或无法访问
                    self.logger.warning(f"清理损坏的缓存文件 {cache_file.name}: {e}")
                    cache_file.unlink(missing_ok=True)
                    cleaned_count += 1
            
            if cleaned_count > 0:
                self.logger.info(f"初始化时清理了 {cleaned_count} 个过期/损坏的缓存文件")
                
        except Exception as e:
            self.logger.error(f"初始化清理缓存文件失败: {e}")
    
    def _persist_entry(self, entry: CacheEntry) -> bool:
        """将缓存条目持久化到文件"""
        try:
            cache_file = self._get_cache_file_path(entry.key)
            
            # 更新条目状态
            entry.persisted = True
            
            # 自定义 JSON 序列化处理器，处理非标准类型
            def _json_default(obj):
                """处理非标准 JSON 类型的默认序列化函数"""
                import numpy as np
                from datetime import datetime, date
                
                # 处理 numpy 类型
                if isinstance(obj, np.integer):
                    return int(obj)
                if isinstance(obj, np.floating):
                    return float(obj)
                if isinstance(obj, np.ndarray):
                    return obj.tolist()
                if isinstance(obj, (datetime, date)):
                    return obj.isoformat()
                # 其他类型：尝试调用 to_dict() 或 __dict__
                try:
                    return obj.__dict__
                except AttributeError:
                    pass
                try:
                    return obj.to_dict()
                except AttributeError:
                    pass
                # 最后手段：转换为字符串
                return str(obj)
            
            # 序列化并保存
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(entry.to_dict(), f, ensure_ascii=False, indent=2, default=_json_default)
            
            self.logger.debug(f"缓存条目已持久化: {cache_file.name}")
            return True
            
        except Exception as e:
            self.logger.error(f"持久化缓存条目失败: {e}")
            return False
    
    def _cleanup_memory_cache(self) -> None:
        """清理内存缓存（LRU策略）"""
        if len(self.memory_cache) <= self.max_memory_entries:
            return
        
        with self.lock:
            # 按最后访问时间排序
            sorted_entries = sorted(
                self.memory_cache.items(),
                key=lambda x: x[1].last_access
            )
            
            # 删除最旧的条目直到满足最大限制
            entries_to_remove = len(sorted_entries) - self.max_memory_entries
            for i in range(entries_to_remove):
                cache_id, entry = sorted_entries[i]
                
                # 如果已持久化，只从内存中移除
                if entry.persisted:
                    self.logger.debug(f"从内存缓存移除持久化条目: {cache_id}")
                else:
                    self.logger.debug(f"从内存缓存移除未持久化条目: {cache_id}")
                
                del self.memory_cache[cache_id]
    
    def _periodic_cleanup(self) -> None:
        """定期清理（清理过期和未使用的缓存）"""
        current_time = time.time()
        if current_time - self._last_cleanup < self._cleanup_interval:
            return
        
        with self.lock:
            # 清理内存缓存
            self._cleanup_memory_cache()
            
            # 清理过期的文件缓存（超过7天）
            try:
                cache_files = list(self.file_cache_dir.glob("*.json"))
                for cache_file in cache_files:
                    try:
                        file_mtime = cache_file.stat().st_mtime
                        if current_time - file_mtime > 7 * 24 * 3600:
                            cache_file.unlink()
                            self.logger.debug(f"删除过期缓存文件: {cache_file.name}")
                    except OSError as e:
                        self.logger.warning(f"无法访问缓存文件 {cache_file.name}: {e}")
            except Exception as e:
                self.logger.error(f"清理文件缓存失败: {e}")
            
            self._last_cleanup = current_time
    
    def set(self, cache_key: CacheKey, data: Dict[str, Any]) -> bool:
        """
        设置缓存。
        
        Args:
            cache_key: 缓存键
            data: 要缓存的数据
        
        Returns:
            缓存成功返回 True，否则返回 False
        """
        with self.lock:
            try:
                cache_id = cache_key.to_hash()
                current_time = time.time()
                
                # 创建缓存条目
                entry = CacheEntry(
                    key=cache_key,
                    data=data,
                    timestamp=current_time,
                    last_access=current_time,
                    access_count=1,
                    persisted=False  # 初始未持久化
                )
                
                # 添加到内存缓存
                self.memory_cache[cache_id] = entry
                self.logger.debug(f"设置缓存: {cache_id}")
                
                # 尝试持久化到文件
                if self._persist_entry(entry):
                    self.logger.debug(f"缓存已持久化: {cache_id}")
                
                # 定期清理
                self._periodic_cleanup()
                
                return True
                
            except Exception as e:
                self.logger.error(f"设置缓存失败: {e}")
                return False
    
    def get(self, cache_key: CacheKey) -> Optional[Dict[str, Any]]:
        """
        获取缓存。
        
        Args:
            cache_key: 缓存键
        
        Returns:
            缓存数据，如果不存在返回 None
        """
        with self.lock:
            try:
                cache_id = cache_key.to_hash()
                
                if cache_id not in self.memory_cache:
                    # 尝试从文件加载
                    cache_file = self._get_cache_file_path(cache_key)
                    if cache_file.exists():
                        try:
                            with open(cache_file, "r", encoding="utf-8") as f:
                                entry_data = json.load(f)
                            
                            entry = CacheEntry.from_dict(entry_data)
                            # 添加到内存缓存
                            self.memory_cache[cache_id] = entry
                            self.logger.debug(f"从文件加载缓存: {cache_id}")
                            
                        except (json.JSONDecodeError, OSError) as e:
                            self.logger.warning(f"从文件加载缓存失败 {cache_id}: {e}")
                            return None
                    else:
                        return None
                
                # 更新访问信息
                entry = self.memory_cache[cache_id]
                entry.last_access = time.time()
                entry.access_count += 1
                
                self.logger.debug(f"获取缓存: {cache_id} (访问次数: {entry.access_count})")
                return entry.data.copy()  # 返回副本以避免修改原始数据
                
            except Exception as e:
                self.logger.error(f"获取缓存失败: {e}")
                return None
    
    def delete(self, cache_key: CacheKey) -> bool:
        """
        删除缓存。
        
        Args:
            cache_key: 缓存键
        
        Returns:
            删除成功返回 True，否则返回 False
        """
        with self.lock:
            try:
                cache_id = cache_key.to_hash()
                
                # 从内存缓存删除
                if cache_id in self.memory_cache:
                    del self.memory_cache[cache_id]
                
                # 从文件缓存删除
                cache_file = self._get_cache_file_path(cache_key)
                if cache_file.exists():
                    cache_file.unlink(missing_ok=True)
                
                self.logger.debug(f"删除缓存: {cache_id}")
                return True
                
            except Exception as e:
                self.logger.error(f"删除缓存失败: {e}")
                return False
    
    def clear_for_audio(self, audio_path: str) -> bool:
        """
        清除指定音频文件的所有缓存。
        
        Args:
            audio_path: 音频文件路径
        
        Returns:
            清除成功返回 True，否则返回 False
        """
        with self.lock:
            try:
                deleted_count = 0
                
                # 收集所有相关的缓存ID
                cache_ids_to_delete = []
                for cache_id, entry in list(self.memory_cache.items()):
                    if entry.key.audio_path == audio_path:
                        cache_ids_to_delete.append(cache_id)
                
                # 从内存缓存删除
                for cache_id in cache_ids_to_delete:
                    del self.memory_cache[cache_id]
                    deleted_count += 1
                
                # 从文件缓存删除
                cache_files = list(self.file_cache_dir.glob("*.json"))
                for cache_file in cache_files:
                    try:
                        with open(cache_file, "r", encoding="utf-8") as f:
                            entry_data = json.load(f)
                        
                        key_data = entry_data.get("key", {})
                        if key_data.get("audio_path") == audio_path:
                            cache_file.unlink(missing_ok=True)
                            deleted_count += 1
                            
                    except (json.JSONDecodeError, OSError, KeyError):
                        # 如果文件损坏，也删除它
                        cache_file.unlink(missing_ok=True)
                
                self.logger.info(f"清除音频文件缓存: {audio_path}, 删除 {deleted_count} 个条目")
                return True
                
            except Exception as e:
                self.logger.error(f"清除音频文件缓存失败: {e}")
                return False
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        with self.lock:
            memory_count = len(self.memory_cache)
            
            # 统计文件缓存
            try:
                file_count = len(list(self.file_cache_dir.glob("*.json")))
            except OSError:
                file_count = 0
            
            # 统计持久化条目
            persisted_count = sum(1 for entry in self.memory_cache.values() if entry.persisted)
            
            # 计算平均访问次数
            total_access = sum(entry.access_count for entry in self.memory_cache.values())
            avg_access = total_access / memory_count if memory_count > 0 else 0
            
            # 计算缓存命中率（需要额外的命中/未命中统计，这里简化为访问次数）
            
            return {
                "memory_entries": memory_count,
                "file_entries": file_count,
                "persisted_entries": persisted_count,
                "total_access_count": total_access,
                "average_access_per_entry": round(avg_access, 2),
                "cache_directory": str(self.file_cache_dir),
                "max_memory_entries": self.max_memory_entries,
                "memory_usage_percent": round((memory_count / self.max_memory_entries) * 100, 2) if self.max_memory_entries > 0 else 0
            }
    
    def cleanup_all(self) -> bool:
        """清理所有缓存"""
        with self.lock:
            try:
                # 清空内存缓存
                self.memory_cache.clear()
                
                # 删除所有文件缓存
                cache_files = list(self.file_cache_dir.glob("*.json"))
                for cache_file in cache_files:
                    cache_file.unlink(missing_ok=True)
                
                self.logger.info("已清理所有缓存")
                return True
                
            except Exception as e:
                self.logger.error(f"清理所有缓存失败: {e}")
                return False
    
    def __del__(self):
        """析构函数，确保资源清理"""
        try:
            # 清理过期的文件缓存
            self._periodic_cleanup()
        except Exception:
            pass  # 忽略析构时的错误


if __name__ == "__main__":
    # 测试缓存管理器
    import sys
    import tempfile
    logging.basicConfig(level=logging.DEBUG)
    
    print("测试 IntermediateCacheManager...")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        cache_dir = tmpdir_path / "test_cache"
        
        manager = IntermediateCacheManager(max_memory_entries=5, file_cache_dir=cache_dir)
        
        # 测试设置和获取缓存
        print("\n1. 测试设置和获取缓存:")
        test_key = CacheKey(
            audio_path="/path/to/test_audio.wav",
            source_lang="zh",
            target_lang="en",
            model_type="turbo",
            compute_precision="int8_float16"
        )
        
        test_data = {
            "segments": [{"text": "测试文本", "start": 0.0, "end": 1.0}],
            "language": "zh",
            "duration": 10.0
        }
        
        # 设置缓存
        success = manager.set(test_key, test_data)
        print(f"  设置缓存结果: {success}")
        
        # 获取缓存
        retrieved = manager.get(test_key)
        print(f"  获取缓存结果: {retrieved is not None}")
        if retrieved:
            print(f"  缓存数据语言: {retrieved.get('language')}")
        
        # 测试缓存统计
        print("\n2. 测试缓存统计:")
        stats = manager.get_stats()
        for key, value in stats.items():
            print(f"  {key}: {value}")
        
        # 测试删除缓存
        print("\n3. 测试删除缓存:")
        deleted = manager.delete(test_key)
        print(f"  删除缓存结果: {deleted}")
        
        # 验证缓存已被删除
        retrieved_after_delete = manager.get(test_key)
        print(f"  删除后获取缓存结果: {retrieved_after_delete is not None}")
        
        # 测试清理指定音频文件
        print("\n4. 测试清理指定音频文件:")
        # 添加多个缓存条目
        keys_to_add = [
            CacheKey("/path/to/audio1.wav", "zh", "en", "turbo", "int8_float16"),
            CacheKey("/path/to/audio1.wav", "zh", "source", "turbo", "int8_float16"),
            CacheKey("/path/to/audio2.wav", "en", "fr", "base", "int8"),
        ]
        
        for key in keys_to_add:
            manager.set(key, {"test": "data"})
        
        stats_before = manager.get_stats()
        print(f"  清理前内存条目: {stats_before['memory_entries']}")
        
        cleared = manager.clear_for_audio("/path/to/audio1.wav")
        print(f"  清理音频1结果: {cleared}")
        
        stats_after = manager.get_stats()
        print(f"  清理后内存条目: {stats_after['memory_entries']}")
        
        print("\n缓存管理器测试完成")