"""Compare the Article 6 profiling override with Panformal's Catala reading.

After lake build, run uv run python scripts/compare_art6.py for the offline check.
To verify the recorded answers too, pass the path to output.catala_en with Catala
1.3.2 on PATH. Source (Apache-2.0), with original cases below, no copied tests:
https://github.com/prisonblues/panformal/tree/dc668da88d4797f78b8b58aeec8e3be46fbf6354/fixtures/ai-act-art6/expected/catala

Use an Annex III 5(b) preparatory credit assessment in 2028, after both start
dates. Panformal's art6_2 answers Yes for high risk (Lexcore violation), No for
exempt (compliant) and Unknown for uncertain (escalate). The last case isolates
the alternative already recorded in obsDerogation: Panformal additionally needs
a finding of no significant harm. Lexcore has no separate input for that fact.
"""

import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

# Profiling, no significant harm, recorded Catala art6_2.
CASES = [
    ("Yes", "Yes", "Yes"),
    ("No", "Yes", "No"),
    ("Unknown", "Yes", "Unknown"),
    ("No", "No", "Yes"),
]
VERDICT = {"Yes": "violation", "No": "compliant", "Unknown": "escalate"}


def catala_answer(source: str, profiling: str, harmless: str) -> str:
    answers = {
        "the_ai_system_is_referred_to_in_annex": "Yes",
        "the_ai_system_is_intended_to_perform_a_2": "Yes",  # preparatory task
        "the_ai_system_does_not_pose_a": harmless,
        "the_ai_system_performs_profiling_of": profiling,
    }
    fields = re.findall(r"^  input (\w+) content Answer", source, re.MULTILINE)
    if not answers.keys() <= set(fields):
        raise ValueError("Unexpected Panformal Article 6 inputs")
    inputs = "\n".join(f"    -- {key}: {answers.get(key, 'Unknown')}" for key in fields)
    case = f"""
```catala
declaration scope Check:
  output result content Reading
scope Check:
  definition result equals output of Reading with {{
{inputs}
  }}
```
"""
    with TemporaryDirectory() as directory:
        path = Path(directory) / "check.catala_en"
        path.write_text(source + case, encoding="utf-8")
        output = subprocess.check_output(
            ["catala", "interpret", "--no-stdlib", str(path), "--scope=Check"], encoding="utf-8"
        )
    return dict(re.findall(r"-- (\w+): (\w+)", output))["art6_2"]


def main() -> None:
    source = Path(sys.argv[1]).read_text(encoding="utf-8-sig") if len(sys.argv) > 1 else None
    lines = ["import Lexcore.EU.AIAct.Art6", "open Lexcore Lexcore.EU.AIAct.Art6"]
    for profiling, harmless, recorded in CASES:
        if source is not None:
            actual = catala_answer(source, profiling, harmless)
            if actual != recorded:
                raise ValueError(f"{profiling=}, {harmless=}: expected {recorded}, got {actual}")
        facts = [
            "(isAiSystem, true)",
            "(creditworthiness, true)",
            "(fraudDetection, false)",
            "(preparatoryTask, true)",
        ]
        if profiling != "Unknown":
            value = {"Yes": "true", "No": "false"}[profiling]
            facts.append(f"(profiling, {value})")
        env = f"Env.ofLists [{', '.join(facts)}] [] [(dateYmd, 20280115)]"
        expected = VERDICT[recorded] if harmless == "Yes" else "compliant"
        lines.append(f"example : pack.verdict ({env}) = .{expected} := by decide")
    subprocess.run(
        ["lake", "env", "lean", "--stdin"], input="\n".join(lines), text=True, check=True
    )


if __name__ == "__main__":
    main()
