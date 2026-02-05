#!/usr/bin/env python3
"""
ADER 最小可运行示例 - 用于理解 ADER 的执行流程

这个脚本模拟了一个简化的 ADER 评估流程，不需要完整的仿真环境
"""

import json
import time
from typing import Dict, Any, List, Optional


# ============================================================================
# 1. 简化的 Action 基类 (对应 common_actions.py)
# ============================================================================

class ActionState:
    INIT = "INIT"
    RUNNING = "RUNNING"
    FINISHED = "FINISHED"
    CANCELED = "CANCELED"


class ActionBase:
    """动作基类 - 所有 ADER 动作的父类"""

    def __init__(self, env):
        self.env = env
        self.state = ActionState.INIT
        self.progress_info = {"STATUS": "", "SCORE": 0.0}
        self.elapsed_time = 0.0

    def start(self):
        """启动动作"""
        self.state = ActionState.RUNNING
        print(f"  [{self.__class__.__name__}] Started")

    def pause(self):
        """暂停动作"""
        if self.state == ActionState.RUNNING:
            self.state = ActionState.PAUSED

    def resume(self):
        """恢复动作"""
        if self.state == ActionState.PAUSED:
            self.state = ActionState.RUNNING

    def stop(self):
        """停止动作"""
        self.state = ActionState.CANCELED
        print(f"  [{self.__class__.__name__}] Stopped")

    def update(self, delta_time: float):
        """每帧更新 - 子类需要实现"""
        self.elapsed_time += delta_time
        self._check_done()

    def is_finished(self) -> bool:
        """检查是否完成"""
        return self.state == ActionState.FINISHED

    def _is_done(self) -> bool:
        """子类实现 - 检查完成条件"""
        return False

    def _check_done(self):
        """内部检查完成状态"""
        if self._is_done():
            self.state = ActionState.FINISHED
            score = self.progress_info.get('SCORE', 0.0)
            print(f"  [{self.__class__.__name__}] Finished! Score: {score}")


# ============================================================================
# 2. 具体动作实现 (对应 custom/*.py)
# ============================================================================

class StepOut(ActionBase):
    """步数限制检查动作"""

    def __init__(self, env, max_step: int = 200):
        super().__init__(env)
        self.max_step = max_step
        self.current_step = 0

    def update(self, delta_time: float):
        self.current_step += 1
        self.progress_info["STATUS"] = f"Step {self.current_step}/{self.max_step}"
        super().update(delta_time)

    def _is_done(self) -> bool:
        if self.current_step >= self.max_step:
            self.progress_info["SCORE"] = 0.0  # 超步数，得0分
            return True
        return False


class PickUpOnGripper(ActionBase):
    """抓取检测动作 (简��版)"""

    def __init__(self, env, obj_name: str, gripper_id: str):
        super().__init__(env)
        self.obj_name = obj_name
        self.gripper_id = gripper_id
        self.phase = 0  # 0=未开始, 1=接近完成, 2=抓取完成
        self.current_step = 0

    def update(self, delta_time: float):
        # 模拟：假设3步后接近完成，6步后抓取完成
        if self.current_step >= 3 and self.phase == 0:
            self.phase = 1
            self.progress_info["SCORE"] = 0.5
            print(f"    [{self.__class__.__name__}] Phase 1: Approaching...")

        if self.current_step >= 6 and self.phase == 1:
            self.phase = 2
            self.progress_info["SCORE"] = 1.0
            print(f"    [{self.__class__.__name__}] Phase 2: Grasped!")

        self.current_step = int(self.elapsed_time / 0.033)  # 假设30FPS
        super().update(delta_time)

    def _is_done(self) -> bool:
        return self.phase == 2


class Follow(ActionBase):
    """跟随检测动作 (简化版)"""

    def __init__(self, env, obj_name: str, bbox: str, gripper_id: str):
        super().__init__(env)
        self.obj_name = obj_name
        self.bbox = bbox
        self.gripper_id = gripper_id

    def update(self, delta_time: float):
        # 模拟：假设2步后跟随完成
        self.elapsed_time += delta_time
        # 在检查完成前先设置分数
        if self.elapsed_time >= 0.066:
            self.progress_info["SCORE"] = 1.0
        self._check_done()

    def _is_done(self) -> bool:
        return self.elapsed_time >= 0.066


# ============================================================================
# 3. 复合动作 (对应 common_actions.py)
# ============================================================================

class ActionList(ActionBase):
    """顺序执行的动作列表"""

    def __init__(self, env):
        super().__init__(env)
        self.actions: List[ActionBase] = []
        self.current_index = 0

    def add_action(self, action: ActionBase):
        self.actions.append(action)

    def start(self):
        super().start()
        if self.actions:
            self.actions[0].start()

    def update(self, delta_time: float):
        if self.current_index >= len(self.actions):
            self.progress_info["SCORE"] = 1.0
            self._check_done()
            return

        current = self.actions[self.current_index]
        current.update(delta_time)

        if current.is_finished():
            self.current_index += 1
            if self.current_index < len(self.actions):
                self.actions[self.current_index].start()
            else:
                self.progress_info["SCORE"] = 1.0
                self._check_done()

    def _is_done(self) -> bool:
        return self.current_index >= len(self.actions)


class ActionSetWaitAny(ActionBase):
    """条件等待 - 任意一个动作完成即退出"""

    def __init__(self, env):
        super().__init__(env)
        self.actions: List[ActionBase] = []

    def add_action(self, action: ActionBase):
        self.actions.append(action)

    def start(self):
        super().start()
        for action in self.actions:
            action.start()

    def update(self, delta_time: float):
        # 检查是否有动作已经完成
        for action in self.actions:
            if action.is_finished():
                self.progress_info["SCORE"] = action.progress_info["SCORE"]
                self._check_done()
                return

        # 更新所有未完成的动作
        for action in self.actions:
            if not action.is_finished():
                action.update(delta_time)

    def _is_done(self) -> bool:
        return any(action.is_finished() for action in self.actions)


# ============================================================================
# 4. ActionManager (对应 action_manager.py)
# ============================================================================

class ActionManager:
    """动作管理器 - 管理所有动作的生命周期"""

    def __init__(self):
        self._act_map: Dict[str, tuple] = {}  # slot -> (name, action)

    def start(self, slot: str, name: str, action: ActionBase):
        """启动一个动作"""
        if slot in self._act_map:
            self.stop(slot)
        action.start()
        if not action.is_finished():
            self._act_map[slot] = (name, action)
            print(f"\n[ActionManager] Started action '{name}' in slot '{slot}'")

    def update(self, delta_time: float):
        """更新所有活跃动作"""
        completed_slots = []

        # 第一阶段：更新所有动作
        for slot, (_, action) in list(self._act_map.items()):
            action.update(delta_time)
            if action.is_finished():
                completed_slots.append(slot)

        # 第二阶段：清理已完成动作
        for slot in completed_slots:
            if slot in self._act_map:
                del self._act_map[slot]

    def stop(self, slot: str):
        """停止指定槽位的动作"""
        if entry := self._act_map.pop(slot, None):
            entry[1].stop()

    def exist_action(self, slot: str) -> bool:
        """检查槽位是否有动作"""
        return slot in self._act_map


# ============================================================================
# 5. AderEnv (对应 ader_base.py)
# ============================================================================

class MockEnv:
    """模拟环境 - 提供仿真环境接口"""
    def __init__(self):
        self.objects = {
            "bottle_001": {"position": [0.5, 0.0, 0.1]},
            "gripper_right": {"position": [0.0, 0.0, 0.3]},
        }


class AderEnv:
    """ADER 环境类"""

    def __init__(self, mock_env):
        self.mock_env = mock_env
        self.action_executor = ActionManager()
        self.execute_action = None
        self.has_done = False

    def do_eval_action(self):
        """启动评估动作"""
        if self.execute_action:
            self.action_executor.start("eval", "task", self.execute_action)

    def action_update(self):
        """更新评估动作"""
        if not self.action_executor.exist_action("eval"):
            self.has_done = True
            return

        # 假设30FPS，每帧约0.033秒
        delta_time = 0.033
        self.action_executor.update(delta_time)

        if self.has_done:
            self.action_executor.stop("eval")


# ============================================================================
# 6. 动作解析器 (对应 action_parsing.py)
# ============================================================================

def parse_action(obj: dict, env) -> ActionBase:
    """解析 JSON 配置为动作对象"""

    for key, value in obj.items():
        if key == "ActionList":
            act = ActionList(env)
            for item in value:
                for k, v in item.items():
                    act.add_action(parse_action({k: v}, env))
            return act

        elif key == "ActionSetWaitAny":
            act = ActionSetWaitAny(env)
            for item in value:
                for k, v in item.items():
                    act.add_action(parse_action({k: v}, env))
            return act

        elif key == "Follow":
            params = value.split("|")
            return Follow(env, params[0], params[1], params[2])

        elif key == "PickUpOnGripper":
            params = value.split("|")
            return PickUpOnGripper(env, params[0], params[1])

        elif key == "StepOut":
            return StepOut(env, max_step=int(value))

        else:
            raise ValueError(f"Unknown action type: {key}")

    return None


def load_problem_from_json(json_path: str) -> dict:
    """从 JSON 文件加载问题配置"""
    with open(json_path, 'r') as f:
        problems = json.load(f)

    # 取第一个问题
    problem_key = f"problem1"
    if problem_key in problems:
        return problems[problem_key]
    else:
        return problems[list(problems.keys())[0]]


# ============================================================================
# 7. 主流程演示
# ============================================================================

def main():
    """主函数 - 演示完整的 ADER 流程"""

    print("=" * 80)
    print("ADER 最小可运行示例")
    print("=" * 80)

    # Step 1: 加载 JSON 配置
    print("\n[Step 1] 加载 JSON 配置...")
    problem_config = load_problem_from_json(
        "/home/eyz/genie_sim/source/geniesim/benchmark/config/llm_task/pick_block_color/0/problems.json"
    )
    print(f"  Problem: {problem_config['Problem']}")

    # Step 2: 创建环境
    print("\n[Step 2] 创建模拟环境...")
    mock_env = MockEnv()
    ader_env = AderEnv(mock_env)

    # Step 3: 解析动作树
    print("\n[Step 3] 解析 JSON 为动作树...")
    action_tree = parse_action(problem_config["Acts"][0], ader_env)
    print("  动作树结构:")
    print("  ActionList (顺序执行)")
    print("    ├─ ActionSetWaitAny (Follow OR StepOut)")
    print("    └─ ActionSetWaitAny (PickUpOnGripper OR StepOut)")

    # Step 4: 设置要执行的动作
    ader_env.execute_action = action_tree

    # Step 5: 启动评估
    print("\n[Step 4] 启动评估...")
    ader_env.do_eval_action()

    # Step 6: 循环更新 (模拟仿真循环)
    print("\n[Step 5] 开始仿真循环 (每0.1秒打印一次状态)...")
    step = 0
    max_steps = 300  # 最多运行300步

    while not ader_env.has_done and step < max_steps:
        ader_env.action_update()

        if step % 10 == 0:  # 每10步打印一次
            print(f"\n  [Step {step}] Current status:")
            if ader_env.action_executor.exist_action("eval"):
                # 这里可以打印更详细的状态
                pass

        step += 1
        time.sleep(0.01)  # 模拟时间流逝

    print("\n" + "=" * 80)
    print("评估完成!")
    print("=" * 80)
    print(f"  总步数: {step}")
    print(f"  完成状态: {'完成' if ader_env.has_done else '超时'}")

    # Step 7: 显示结果
    print("\n[Step 6] 动作执行结果:")
    # 这里可以遍历 action_tree 打印每个动作的最终状态


if __name__ == "__main__":
    main()


# the core of code practice:
# 1. 代码文件之间的逻辑
# 2. 微调
# 3. 删减掉核心的代码 补全重写 回忆语法逻辑
