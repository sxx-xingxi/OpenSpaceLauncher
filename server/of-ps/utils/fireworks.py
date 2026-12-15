"""烟火大会状态。

客户端靠场景数据里的 ``SceneData.fireworks_info`` 决定要不要加载烟火 prefab，
只发 FireworksStartNotice 不会播 —— 所以这里保存"某个场景当前在放什么"，
由 make_SceneDataNotice 带出去。
"""

import time

# scene_id -> (fireworks_id, duration_seconds, start_time)
_state = {}

DEFAULT_DURATION = 900


def set_firework(scene_id, fireworks_id, duration=None, start_time=None):
    """记录某个场景的烟火状态，返回实际写入的 (id, duration, start)。"""
    duration = int(duration or DEFAULT_DURATION)
    start = int(start_time or time.time())
    _state[int(scene_id)] = (int(fireworks_id), duration, start)
    return _state[int(scene_id)]


def clear(scene_id):
    _state.pop(int(scene_id), None)


def get_firework(scene_id):
    """取场景状态；已过期返回 None。"""
    item = _state.get(int(scene_id))
    if not item:
        return None
    fireworks_id, duration, start = item
    if fireworks_id <= 0:
        return None
    if start + duration <= time.time():
        return None
    return item
