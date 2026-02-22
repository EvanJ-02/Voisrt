import logging
import platform
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
import ctypes
import ctypes.wintypes

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    psutil = None


class SystemProfiler:
    """
    系统性能分析器，负责检测硬件配置并提供优化建议。
    
    检测内容：
    1. CPU信息：核心数、型号、指令集支持（AVX2、AVX-512）
    2. 内存信息：总内存、可用内存
    3. GPU信息：是否存在、型号、VRAM大小
    4. 操作系统信息
    
    基于检测结果提供优化建议（根据V2.2路线图的自动策略表）。
    """
    
    def __init__(self):
        self.logger = logging.getLogger("voisrt.system_profiler")
        self._cpu_info_cache = None
        self._gpu_info_cache = None
        self._memory_info_cache = None
        self._torch = None
        self._torch_checked = False

        if not PSUTIL_AVAILABLE:
            self.logger.warning("psutil 不可用，部分系统信息将无法获取")
    
    def get_cpu_info(self) -> Dict[str, Any]:
        """获取CPU信息"""
        if self._cpu_info_cache is not None:
            return self._cpu_info_cache.copy()
        
        info = {
            "architecture": platform.machine(),
            "processor": platform.processor(),
            "cores": self._get_cpu_cores(),
            "logical_cores": self._get_logical_cores(),
            "instruction_sets": self._get_instruction_sets(),
            "frequency": self._get_cpu_frequency(),
        }
        
        self._cpu_info_cache = info
        self.logger.debug(f"CPU信息: {info}")
        return info.copy()
    
    def get_memory_info(self) -> Dict[str, Any]:
        """获取内存信息（单位：GB）"""
        if self._memory_info_cache is not None:
            return self._memory_info_cache.copy()
        
        info = {
            "total_gb": 0.0,
            "available_gb": 0.0,
            "used_gb": 0.0,
            "percent": 0.0,
        }
        
        if PSUTIL_AVAILABLE:
            try:
                memory = psutil.virtual_memory()
                info.update({
                    "total_gb": round(memory.total / (1024**3), 2),
                    "available_gb": round(memory.available / (1024**3), 2),
                    "used_gb": round(memory.used / (1024**3), 2),
                    "percent": memory.percent,
                })
            except Exception as e:
                self.logger.warning(f"获取内存信息失败: {e}")
        
        self._memory_info_cache = info
        self.logger.debug(f"内存信息: {info}")
        return info.copy()
    
    def get_gpu_info(self) -> Dict[str, Any]:
        """获取GPU信息"""
        if self._gpu_info_cache is not None:
            return self._gpu_info_cache.copy()

        cuda_device_count = self._get_ct2_cuda_device_count()

        if not self._torch_checked:
            self._torch_checked = True
            try:
                import torch
                self._torch = torch
            except ImportError:
                self._torch = None

        info = {
            "has_gpu": False,
            "gpu_count": 0,
            "gpus": [],
            "total_vram_gb": 0.0,
            "max_vram_gb": 0.0,
            "cuda_available": False,
        }

        if cuda_device_count > 0:
            info["cuda_available"] = True
            info["gpu_count"] = cuda_device_count
            info["has_gpu"] = True

        if self._torch is not None:
            try:
                if not info["cuda_available"]:
                    info["cuda_available"] = self._torch.cuda.is_available()
                if info["cuda_available"]:
                    info["gpu_count"] = self._torch.cuda.device_count()
                    info["has_gpu"] = info["gpu_count"] > 0

                    gpus = []
                    total_vram = 0
                    max_vram = 0
                    for i in range(info["gpu_count"]):
                        gpu_name = self._torch.cuda.get_device_name(i)
                        vram_bytes = self._torch.cuda.get_device_properties(i).total_memory
                        vram_gb = round(vram_bytes / (1024**3), 2)
                        total_vram += vram_gb
                        max_vram = max(max_vram, vram_gb)

                        gpu_info = {
                            "index": i,
                            "name": gpu_name,
                            "vram_gb": vram_gb,
                            "compute_capability": self._torch.cuda.get_device_capability(i),
                        }
                        gpus.append(gpu_info)

                    info["gpus"] = gpus
                    info["total_vram_gb"] = round(total_vram, 2)
                    info["max_vram_gb"] = round(max_vram, 2)

            except Exception as e:
                self.logger.warning(f"通过torch获取GPU信息失败: {e}")
        
        # 如果torch不可用或检测失败，尝试通过nvidia-smi检测
        if platform.system() == "Windows":
            nvidia_info = self._get_nvidia_gpu_info_windows()
            if nvidia_info:
                info["has_gpu"] = True
                info["gpus"] = nvidia_info.get("gpus", [])
                if info["gpu_count"] <= 0:
                    info["gpu_count"] = nvidia_info.get("gpu_count", 0)
                info["total_vram_gb"] = nvidia_info.get("total_vram_gb", info["total_vram_gb"])
                info["max_vram_gb"] = nvidia_info.get("max_vram_gb", info["max_vram_gb"])
        
        self._gpu_info_cache = info
        self.logger.debug(f"GPU信息: {info}")
        return info.copy()
    
    def get_system_info(self) -> Dict[str, Any]:
        """获取系统综合信息"""
        cpu_info = self.get_cpu_info()
        memory_info = self.get_memory_info()
        gpu_info = self.get_gpu_info()
        
        system_info = {
            "platform": platform.system(),
            "platform_version": platform.version(),
            "platform_release": platform.release(),
            "python_version": platform.python_version(),
            "cpu": cpu_info,
            "memory": memory_info,
            "gpu": gpu_info,
            "has_avx2": "AVX2" in cpu_info.get("instruction_sets", []),
            "has_avx512": "AVX512" in cpu_info.get("instruction_sets", []),
        }
        
        return system_info
    
    def get_optimization_recommendation(self) -> Dict[str, Any]:
        """
        根据系统配置提供优化建议（基于Unhandled exception.md的最新自动策略表）。
        
        自动策略表：
          环境                            模型    精度           device
          ------------------------------- ------- -------------- --------
          GPU ≥8GB                       medium  float16        cuda
          GPU 5~8GB                      medium  int8_float16   cuda
          GPU 3~5GB                      medium  int8_float16   cuda
          GPU <3GB                       base    int8_float16   cuda
          CPU + AVX2 + RAM ≥16GB + ≥8核 medium  int8           cpu
          CPU + AVX2 + RAM 12~16GB      base    int8           cpu
          CPU 无 AVX2                    base    int8           cpu
        """
        system_info = self.get_system_info()
        
        gpu_info = system_info["gpu"]
        cpu_info = system_info["cpu"]
        memory_info = system_info["memory"]
        
        has_gpu = gpu_info["has_gpu"]
        has_cuda = gpu_info["cuda_available"]
        total_vram_gb = gpu_info.get("max_vram_gb") or gpu_info["total_vram_gb"]
        
        has_avx2 = system_info["has_avx2"]
        total_ram_gb = memory_info["total_gb"]
        cpu_cores = cpu_info["cores"]
        
        recommendation = {
            "device": "cpu",           # "cpu" 或 "cuda"
            "model_type": "base",      # "base" 或 "medium"
            "compute_precision": "int8",  # "int8", "int8_float16", "float16"
            "reason": "",
            "system_profile": system_info,
        }
        
        # GPU优先策略
        if has_gpu and has_cuda:
            if total_vram_gb >= 8:
                recommendation.update({
                    "device": "cuda",
                    "model_type": "medium",
                    "compute_precision": "float16",
                    "reason": f"GPU VRAM充足 ({total_vram_gb}GB ≥ 8GB)"
                })
            elif total_vram_gb >= 3:
                recommendation.update({
                    "device": "cuda",
                    "model_type": "medium",
                    "compute_precision": "int8_float16",
                    "reason": f"GPU VRAM中等 ({total_vram_gb}GB 在 3~8GB 之间)"
                })
            else:
                recommendation.update({
                    "device": "cuda",
                    "model_type": "base",
                    "compute_precision": "int8_float16",
                    "reason": f"GPU VRAM较小 ({total_vram_gb}GB < 3GB)"
                })
        
        # CPU策略
        else:
            if has_avx2:
                if total_ram_gb >= 16 and cpu_cores >= 8:
                    recommendation.update({
                        "device": "cpu",
                        "model_type": "medium",
                        "compute_precision": "int8",
                        "reason": f"CPU有AVX2, RAM充足 ({total_ram_gb}GB ≥ 16GB), 核心数足够 ({cpu_cores} ≥ 8)"
                    })
                elif total_ram_gb >= 12:
                    recommendation.update({
                        "device": "cpu",
                        "model_type": "base",
                        "compute_precision": "int8",
                        "reason": f"CPU有AVX2, RAM中等 ({total_ram_gb}GB 在 12~16GB 之间)"
                    })
                else:
                    recommendation.update({
                        "device": "cpu",
                        "model_type": "base",
                        "compute_precision": "int8",
                        "reason": f"CPU有AVX2, RAM较小 ({total_ram_gb}GB < 12GB)"
                    })
            else:
                # 无AVX2，强制base
                recommendation.update({
                    "device": "cpu",
                    "model_type": "base",
                    "compute_precision": "int8",
                    "reason": "CPU不支持AVX2指令集"
                })
        
        self.logger.info(f"优化建议: {recommendation}")
        return recommendation
    
    def _get_cpu_cores(self) -> int:
        """获取物理CPU核心数"""
        if PSUTIL_AVAILABLE:
            try:
                return psutil.cpu_count(logical=False) or 0
            except Exception:
                pass
        
        # 备用方法
        import os
        return os.cpu_count() or 0
    
    def _get_logical_cores(self) -> int:
        """获取逻辑CPU核心数"""
        if PSUTIL_AVAILABLE:
            try:
                return psutil.cpu_count(logical=True) or 0
            except Exception:
                pass
        
        # 备用方法
        import os
        return os.cpu_count() or 0
    
    def _get_cpu_frequency(self) -> float:
        """获取CPU频率（GHz）"""
        if PSUTIL_AVAILABLE:
            try:
                freq = psutil.cpu_freq()
                if freq:
                    return round(freq.current / 1000, 2)  # 转换为GHz
            except Exception:
                pass
        
        return 0.0
    
    def _get_instruction_sets(self) -> List[str]:
        """检测CPU支持的指令集"""
        instruction_sets = []
        
        # 使用cpuid检测
        try:
            # 检查AVX支持 (ECX bit 28)
            if self._check_cpuid_avx():
                instruction_sets.append("AVX")
            
            # 检查AVX2支持 (EBX bit 5)
            if self._check_cpuid_avx2():
                instruction_sets.append("AVX2")
            
            # 检查AVX-512支持
            if self._check_cpuid_avx512():
                instruction_sets.append("AVX512")
                
        except Exception as e:
            self.logger.warning(f"CPUID检测失败: {e}")
            # 备用方法：通过CPU型号判断
            instruction_sets.extend(self._guess_instruction_sets_from_cpu_name())
        
        return instruction_sets
    
    def _check_cpuid_avx(self) -> bool:
        """检查是否支持AVX（使用cpuid指令）"""
        try:
            # Windows上的cpuid调用
            if platform.system() == "Windows":
                import ctypes
                
                class CPUID(ctypes.Structure):
                    _fields_ = [
                        ("eax", ctypes.c_uint32),
                        ("ebx", ctypes.c_uint32),
                        ("ecx", ctypes.c_uint32),
                        ("edx", ctypes.c_uint32),
                    ]
                
                # 使用ctypes调用cpuid
                def cpuid(eax_val):
                    c = CPUID()
                    c.eax = eax_val
                    c.ebx = c.ecx = c.edx = 0
                    
                    # Windows上的cpuid调用
                    ctypes.windll.kernel32.__cpuid(ctypes.byref(c), eax_val)
                    return c
                
                # 获取特性标志
                c = cpuid(1)
                # ECX bit 28 = AVX
                return bool(c.ecx & (1 << 28))
            
        except Exception:
            pass
        
        return False
    
    def _check_cpuid_avx2(self) -> bool:
        """检查是否支持AVX2"""
        try:
            if platform.system() == "Windows":
                import ctypes
                
                class CPUID(ctypes.Structure):
                    _fields_ = [
                        ("eax", ctypes.c_uint32),
                        ("ebx", ctypes.c_uint32),
                        ("ecx", ctypes.c_uint32),
                        ("edx", ctypes.c_uint32),
                    ]
                
                def cpuid(eax_val, ecx_val=0):
                    c = CPUID()
                    c.eax = eax_val
                    c.ecx = ecx_val
                    c.ebx = c.edx = 0
                    
                    ctypes.windll.kernel32.__cpuidex(ctypes.byref(c), eax_val, ecx_val)
                    return c
                
                # AVX2在CPUID leaf 7, subleaf 0, EBX bit 5
                c = cpuid(7, 0)
                return bool(c.ebx & (1 << 5))
            
        except Exception:
            pass
        
        return False
    
    def _check_cpuid_avx512(self) -> bool:
        """检查是否支持AVX-512"""
        try:
            if platform.system() == "Windows":
                import ctypes
                
                class CPUID(ctypes.Structure):
                    _fields_ = [
                        ("eax", ctypes.c_uint32),
                        ("ebx", ctypes.c_uint32),
                        ("ecx", ctypes.c_uint32),
                        ("edx", ctypes.c_uint32),
                    ]
                
                def cpuid(eax_val, ecx_val=0):
                    c = CPUID()
                    c.eax = eax_val
                    c.ecx = ecx_val
                    c.ebx = c.edx = 0
                    
                    ctypes.windll.kernel32.__cpuidex(ctypes.byref(c), eax_val, ecx_val)
                    return c
                
                # AVX-512在CPUID leaf 7, subleaf 0, EBX bits 16-19, 30-31
                c = cpuid(7, 0)
                # 检查AVX512F (bit 16)
                return bool(c.ebx & (1 << 16))
            
        except Exception:
            pass
        
        return False
    
    def _guess_instruction_sets_from_cpu_name(self) -> List[str]:
        """根据CPU型号猜测支持的指令集（备用方法）"""
        cpu_name = platform.processor().lower()
        instruction_sets = []
        
        # 简单的型号匹配（不准确，仅作备用）
        avx2_cpu_keywords = [
            "core i7", "core i9", "xeon", "ryzen", 
            "intel i7", "intel i9", "amd ryzen"
        ]
        
        avx512_cpu_keywords = [
            "xeon", "core i9", "intel i9"
        ]
        
        for keyword in avx2_cpu_keywords:
            if keyword in cpu_name:
                instruction_sets.append("AVX2")
                break
        
        for keyword in avx512_cpu_keywords:
            if keyword in cpu_name:
                instruction_sets.append("AVX512")
                break
        
        return instruction_sets

    def _get_subprocess_flags(self) -> int:
        """
        获取 subprocess 的创建标志。
        在 Windows 上，使用 CREATE_NO_WINDOW 标志来隐藏控制台窗口。
        """
        if sys.platform == "win32":
            return subprocess.CREATE_NO_WINDOW
        return 0

    def _get_nvidia_gpu_info_windows(self) -> Optional[Dict[str, Any]]:
        """在Windows上通过nvidia-smi获取GPU信息"""
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=5,
                creationflags=self._get_subprocess_flags()
            )
            
            if result.returncode == 0 and result.stdout.strip():
                lines = result.stdout.strip().split("\n")
                gpus = []
                total_vram = 0
                max_vram = 0
                
                for i, line in enumerate(lines):
                    parts = line.split(", ")
                    if len(parts) >= 2:
                        gpu_name = parts[0].strip()
                        vram_mb = float(parts[1].strip())
                        vram_gb = round(vram_mb / 1024, 2)
                        total_vram += vram_gb
                        max_vram = max(max_vram, vram_gb)
                        
                        gpu_info = {
                            "index": i,
                            "name": gpu_name,
                            "vram_gb": vram_gb,
                        }
                        gpus.append(gpu_info)
                
                if gpus:
                    return {
                        "has_gpu": True,
                        "gpu_count": len(gpus),
                        "gpus": gpus,
                        "total_vram_gb": round(total_vram, 2),
                        "max_vram_gb": round(max_vram, 2),
                    }
                    
        except (subprocess.SubprocessError, FileNotFoundError, ValueError) as e:
            self.logger.debug(f"nvidia-smi检测失败: {e}")
        
        return None

    def _get_ct2_cuda_device_count(self) -> int:
        try:
            import ctranslate2

            return int(ctranslate2.get_cuda_device_count())
        except Exception:
            return 0


def create_system_profile_report() -> str:
    """创建系统分析报告（用于日志和调试）"""
    profiler = SystemProfiler()
    system_info = profiler.get_system_info()
    recommendation = profiler.get_optimization_recommendation()
    
    report_lines = []
    report_lines.append("=" * 60)
    report_lines.append("Voisrt 系统分析报告")
    report_lines.append("=" * 60)
    
    report_lines.append("\n[系统信息]")
    report_lines.append(f"  操作系统: {system_info['platform']} {system_info['platform_release']}")
    report_lines.append(f"  Python版本: {system_info['python_version']}")
    
    report_lines.append("\n[CPU信息]")
    cpu = system_info["cpu"]
    report_lines.append(f"  处理器: {cpu.get('processor', '未知')}")
    report_lines.append(f"  物理核心: {cpu.get('cores', 0)}")
    report_lines.append(f"  逻辑核心: {cpu.get('logical_cores', 0)}")
    report_lines.append(f"  频率: {cpu.get('frequency', 0.0)} GHz")
    report_lines.append(f"  指令集: {', '.join(cpu.get('instruction_sets', []))}")
    
    report_lines.append("\n[内存信息]")
    memory = system_info["memory"]
    report_lines.append(f"  总内存: {memory['total_gb']} GB")
    report_lines.append(f"  可用内存: {memory['available_gb']} GB")
    report_lines.append(f"  使用率: {memory['percent']}%")
    
    report_lines.append("\n[GPU信息]")
    gpu = system_info["gpu"]
    if gpu["has_gpu"]:
        report_lines.append(f"  GPU数量: {gpu['gpu_count']}")
        report_lines.append(f"  CUDA可用: {gpu['cuda_available']}")
        report_lines.append(f"  最大单卡VRAM: {gpu.get('max_vram_gb', 0.0)} GB")
        report_lines.append(f"  总VRAM: {gpu['total_vram_gb']} GB")
        for g in gpu["gpus"]:
            report_lines.append(f"  GPU {g['index']}: {g['name']} ({g['vram_gb']} GB)")
    else:
        report_lines.append("  未检测到GPU")
    
    report_lines.append("\n[优化建议]")
    report_lines.append(f"  设备: {recommendation['device']}")
    report_lines.append(f"  模型类型: {recommendation['model_type']}")
    report_lines.append(f"  计算精度: {recommendation['compute_precision']}")
    report_lines.append(f"  原因: {recommendation['reason']}")
    
    report_lines.append("\n" + "=" * 60)
    
    return "\n".join(report_lines)


if __name__ == "__main__":
    # 测试系统分析器
    import sys
    logging.basicConfig(level=logging.INFO)
    
    print("测试 SystemProfiler...")
    
    profiler = SystemProfiler()
    
    print("\n1. 系统信息:")
    system_info = profiler.get_system_info()
    for key, value in system_info.items():
        if key not in ["cpu", "memory", "gpu"]:
            print(f"  {key}: {value}")
    
    print("\n2. CPU信息:")
    cpu_info = system_info["cpu"]
    for key, value in cpu_info.items():
        print(f"  {key}: {value}")
    
    print("\n3. 内存信息:")
    memory_info = system_info["memory"]
    for key, value in memory_info.items():
        print(f"  {key}: {value}")
    
    print("\n4. GPU信息:")
    gpu_info = system_info["gpu"]
    for key, value in gpu_info.items():
        if key != "gpus":
            print(f"  {key}: {value}")
    for gpu in gpu_info.get("gpus", []):
        print(f"  GPU {gpu['index']}: {gpu['name']} ({gpu['vram_gb']} GB)")
    
    print("\n5. 优化建议:")
    recommendation = profiler.get_optimization_recommendation()
    for key, value in recommendation.items():
        if key != "system_profile":
            print(f"  {key}: {value}")
    
    print("\n6. 完整报告:")
    print(create_system_profile_report())
    
    print("\n系统分析器测试完成")
