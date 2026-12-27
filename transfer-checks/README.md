# Transfer cases

Six new shift-change questions and two unrelated controls. Two include a file, four provide the relevant facts inline. No prompt requests a Skill. Compare the original plugin with a single revision on the same inputs. Keep the paired answer checks separate from calls to the Skill. Use one run per arm per revision (exploratory, not a population estimate). Preserve missed answers, false calls and format failures.

Run from the root of a trusted copy with `claude plugin eval . --eval-dir transfer-checks --scaffold --trust-plugin --no-publish --ablation with-without --threshold 0.8 --runs 1 --concurrency 1`. The two fixture scripts write fictional notes in a temporary project. Running an evaluation may incur model charges. No customer data is needed.
