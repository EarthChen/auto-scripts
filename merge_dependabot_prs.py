#!/usr/bin/env python3
"""
Dependabot PR 批量审批合并脚本

工作流:
1. 查询 apache/dubbo 仓库中 dependabot 提交的 open PR
2. 检查每个 PR 的 CI 状态
3. 列出 CI 全部通过的 PR 供用户确认
4. 用户确认后，对每个 PR 执行 Approve (LGTM) + Merge
"""

import json
import subprocess
import sys


REPO = "apache/dubbo"
AUTHOR = "dependabot[bot]"


def run_gh(args: list[str]) -> str:
    result = subprocess.run(
        ["gh"] + args,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"[ERROR] gh {' '.join(args)}")
        print(f"  stderr: {result.stderr.strip()}")
        return ""
    return result.stdout.strip()


def list_dependabot_prs() -> list[dict]:
    output = run_gh([
        "pr", "list",
        "--repo", REPO,
        "--author", AUTHOR,
        "--state", "open",
        "--limit", "50",
        "--json", "number,title,url,createdAt",
    ])
    if not output:
        return []
    return json.loads(output)


def check_ci_status(pr_number: int) -> str:
    output = run_gh([
        "pr", "checks", str(pr_number),
        "--repo", REPO,
        "--json", "name,state",
    ])
    if not output:
        return "UNKNOWN"
    checks = json.loads(output)
    if not checks:
        return "NO_CHECKS"
    states = [c["state"] for c in checks]
    if all(s == "SUCCESS" for s in states):
        return "ALL_PASS"
    if any(s == "FAILURE" for s in states):
        return "HAS_FAILURE"
    if any(s == "PENDING" for s in states):
        return "PENDING"
    return "UNKNOWN"


def approve_pr(pr_number: int) -> bool:
    output = run_gh([
        "pr", "review", str(pr_number),
        "--repo", REPO,
        "--approve",
        "--body", "LGTM",
    ])
    return output is not None


def merge_pr(pr_number: int) -> bool:
    output = run_gh([
        "pr", "merge", str(pr_number),
        "--repo", REPO,
        "--squash",
    ])
    return output is not None


def main():
    print(f"=== Dependabot PR 批量审批合并工具 ===")
    print(f"仓库: {REPO}")
    print()

    # Step 1: 查询 PR
    print("[1/4] 查询 dependabot 提交的 open PR...")
    prs = list_dependabot_prs()
    if not prs:
        print("没有找到 dependabot 的 open PR")
        return

    print(f"  找到 {len(prs)} 个 PR")
    print()

    # Step 2: 检查 CI 状态
    print("[2/4] 检查 CI 状态...")
    passed_prs = []
    failed_prs = []

    for pr in prs:
        num = pr["number"]
        ci_result = check_ci_status(num)
        pr["ci_status"] = ci_result
        status_icon = "✅" if ci_result == "ALL_PASS" else "❌"
        print(f"  {status_icon} #{num} [{ci_result}] {pr['title']}")

        if ci_result == "ALL_PASS":
            passed_prs.append(pr)
        else:
            failed_prs.append(pr)

    print()
    print(f"CI 通过: {len(passed_prs)} 个 | 未通过: {len(failed_prs)} 个")
    print()

    if not passed_prs:
        print("没有 CI 全部通过的 PR，退出")
        return

    # Step 3: 用户确认
    print("[3/4] 以下 PR 将被 Approve + Merge:")
    print("-" * 80)
    for pr in passed_prs:
        print(f"  #{pr['number']}: {pr['title']}")
        print(f"    {pr['url']}")
    print("-" * 80)
    print()

    confirm = input(f"确认对以上 {len(passed_prs)} 个 PR 执行 Approve (LGTM) + Merge? [y/N]: ").strip().lower()
    if confirm != "y":
        print("已取消操作")
        return

    print()

    # Step 4: 执行 Approve + Merge
    print("[4/4] 执行 Approve + Merge...")
    success_count = 0
    fail_count = 0

    for pr in passed_prs:
        num = pr["number"]
        print(f"\n  处理 #{num}: {pr['title']}")

        print(f"    Approving...", end=" ")
        if approve_pr(num):
            print("✅")
        else:
            print("❌ Approve 失败，跳过 Merge")
            fail_count += 1
            continue

        print(f"    Merging...", end=" ")
        if merge_pr(num):
            print("✅")
            success_count += 1
        else:
            print("❌ Merge 失败")
            fail_count += 1

    print()
    print("=" * 40)
    print(f"完成! 成功: {success_count} | 失败: {fail_count}")


if __name__ == "__main__":
    main()
