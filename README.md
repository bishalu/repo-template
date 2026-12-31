# repo-template

**Start a Python or TypeScript project with its checks already working.** One command renames the template to your
project and deletes the language you don't need.

Say you ask an agent to keep your pricing logic apart from the network code. It does, for a while. Then one day a
pricing function calls an API directly, and you find out when the tests need a server to run. Here, that commit is
refused.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/start-dark.svg">
  <img alt="A setup command renames the template to order-desk and removes its TypeScript files. A commit that imports httpx in core is refused." src="docs/images/start-light.svg">
</picture>

## Start a project

You need [uv](https://docs.astral.sh/uv/), the [GitHub CLI](https://cli.github.com), Python 3.11 or later, and Node 24
if you keep TypeScript.

```sh
gh repo create order-desk --private --template bishalu/repo-template --clone
cd order-desk
git submodule update --init
python3 scripts/init.py order-desk --stack both
```

Use `--stack python` or `--stack ts` for one language. The command changes the files, then prints the last few steps for
you to run: install the packages, switch the checks on, commit and push.

That first commit includes `LINTEL_OWNER=1`, which is how you approve changes to the project's checks. The agent rules
that come with the project don't let Claude Code use it.

## What gets checked

| If someone | This stops it |
|---|---|
| Calls an API from your core logic | The layer check |
| Gives a missing setting a quiet default | [lintel](https://github.com/bishalu/lintel), the lint rules and commit check |
| Uses a response without checking its shape | lintel |
| Commits an API key | gitleaks |
| Leaves code that nothing uses | knip and vulture |
| Breaks a type or a test | TypeScript, Pyright, Vitest and pytest |

These run when you commit, again when you push, and on GitHub for every pull request.

## What's inside

There's a small working program in each language, so you have an example to copy from. It fetches a profile, checks it
and logs a greeting. The code is in three layers, and [the architecture page](docs/architecture.md) explains what goes
where.

Claude Code gets a hook that refuses commands that skip the checks. When you correct an agent twice for the same thing,
the [`/correct`](.claude/skills/correct/SKILL.md) skill turns your correction into a check.

I decide what the template checks, and agents wrote most of the code. A test follows the steps above on Linux and macOS
for all three choices of language, then tries to commit a mistake in each project.

[MIT license](LICENSE)
