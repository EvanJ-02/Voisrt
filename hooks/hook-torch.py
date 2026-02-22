# Hook for PyTorch to fix circular import issues in PyInstaller
# This hook helps resolve the "torch.autograd" attribute error during frozen execution

from PyInstaller.utils.hooks import collect_submodules, collect_data_files

# 1. Collect all submodules first
hiddenimports = collect_submodules('torch')

# 2. Define modules to exclude (tests, benchmarks, etc.)
excluded_prefixes = [
    'torch.testing',
    'torch.distributed.elastic.agent.server.test',
    'torch.utils.benchmark',
    'torch.utils.tensorboard', 
    'torch.utils.collect_env',
    'torch.utils.show_pickle',
]

# 3. Filter hiddenimports
hiddenimports = [
    m for m in hiddenimports 
    if not any(m.startswith(prefix) for prefix in excluded_prefixes)
]

# 4. Ensure critical modules are explicitly included
required_modules = [
    'torch._C',
    'torch._VF',
    'torch.autograd',
    'torch.autograd.function',
    'torch.jit',
    'torch.nn',
    'torch.utils.data',
]
for mod in required_modules:
    if mod not in hiddenimports:
        hiddenimports.append(mod)

# 5. Collect data files (DLLs, etc.)
datas = collect_data_files('torch', subdir='lib')