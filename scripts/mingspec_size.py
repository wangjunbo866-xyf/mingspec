"""Advisory physical-line counts for explicitly selected specifications."""

from pathlib import Path


def spec_kind(spec):
    parts = spec.split('/')
    if (parts[:2] != ['mingspec', 'specs'] or parts[-1] != 'spec.md'
            or not all(part and part not in ('.', '..') for part in parts)
            or '\\' in spec):
        return None
    if len(parts) == 5:
        return 'main'
    if len(parts) == 7 and parts[4] == 'patches':
        return 'candidate'
    return None


def check_spec_size(root, spec):
    kind = spec_kind(spec)
    if kind is None:
        print('参数错误：--spec 必须是 mingspec/specs/<domain>/<module>/spec.md '
              '或 mingspec/specs/<domain>/<module>/patches/<patch-id>/spec.md 相对路径。')
        return 2
    try:
        project = Path(root).resolve(strict=True)
        if not project.is_dir():
            raise ValueError('项目根不是目录')
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'项目根无效：{exc}')
        return 1
    try:
        path = (project / spec).resolve(strict=True)
        relative = path.relative_to(project).as_posix()
        if spec_kind(relative) != kind:
            raise ValueError('实际目标必须是同类规范规格，主规格与 Patch 候选不能互相冒充')
        if not path.is_file():
            raise ValueError('目标不是普通文件')
        data = path.read_bytes()
        data.decode('utf-8')
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'未检查 {spec}：{exc}')
        return 4
    lines = data.count(b'\n') + int(bool(data) and not data.endswith(b'\n'))
    print(f'{spec}: {lines} 行（阈值 300）')
    if lines > 300:
        print('提醒：超过 300 行。请评估职责边界并给出具体拆分建议或保留理由；不强制拆分。')
    print('仅完成篇幅统计，不代表语义完整或业务验收通过。')
    return 0
