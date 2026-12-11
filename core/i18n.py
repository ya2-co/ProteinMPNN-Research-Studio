"""Shared UI keys; no Qt dependency or implicit machine translation."""
from types import MappingProxyType

_MESSAGES = MappingProxyType({
    'page.home': ('ホーム', 'Home'),
    'page.design': ('配列設計', 'Sequence Design'),
    'page.results': ('結果・構造評価', 'Results & Structure Evaluation'),
    'page.settings': ('設定', 'Settings'),
    'action.save': ('保存', 'Save'),
    'action.open': ('開く', 'Open'),
    'action.cancel': ('キャンセル', 'Cancel'),
    'action.run': ('実行', 'Run'),
    'action.resume': ('再開', 'Resume'),
    'action.export': ('出力', 'Export'),
    'settings.language': ('表示言語', 'Language'),
    'settings.project_root': ('研究データ保存先', 'Project storage'),
    'settings.threads': ('CPUスレッド数', 'CPU threads'),
    'settings.retention': ('保存レベル', 'Retention level'),
    'settings.selection_count': ('初期選別件数', 'Default selection count'),
    'status.pending': ('待機中', 'Pending'),
    'status.running': ('実行中', 'Running'),
    'status.completed': ('完了', 'Completed'),
    'status.failed': ('失敗', 'Failed'),
    'status.cancelled': ('中断', 'Cancelled'),
    'status.interrupted': ('中断・再開可能', 'Interrupted'),
    'status.progress': ('{done}/{total} 件完了', '{done}/{total} completed'),
})


def tr(key, language='ja', **values):
    if language not in ('ja','en'):
        raise ValueError('Unsupported language')
    return _MESSAGES[key][0 if language == 'ja' else 1].format(**values)
