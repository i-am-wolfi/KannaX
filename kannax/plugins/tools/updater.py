import asyncio
from time import time

from git import Repo
from git.exc import GitCommandError

from kannax import Config, Message, get_collection, pool, kannax
from kannax.utils import runcmd

LOG = kannax.getLogger(__name__)
CHANNEL = kannax.getCLogger(__name__)

FROZEN = get_collection("FROZEN")


def _update_remote(repo: Repo) -> str:
    """O origin é o repo do próprio bot; upstream é só o projeto de origem."""
    names = [r.name for r in repo.remotes]
    if "origin" in names:
        return "origin"
    wanted = Config.UPSTREAM_REPO.rstrip("/").removesuffix(".git").lower()
    for remote in repo.remotes:
        url = remote.url.rstrip("/").removesuffix(".git").lower()
        if wanted and (wanted in url or url in wanted):
            return remote.name
    if Config.UPSTREAM_REMOTE in names:
        return Config.UPSTREAM_REMOTE
    return names[0] if names else "origin"


def _version_tag(repo: Repo):
    tags = [t for t in repo.tags if t.name.startswith("v")]
    return max(tags, key=lambda t: t.commit.committed_datetime).name if tags else None


def _pending_commits(repo: Repo, branch: str):
    """Devolve (commits, url, no_remote).

    Commits vindos do remote têm prioridade; se não houver, usa os commits
    locais desde a última tag de versão (cada commit conta como atualização).
    """
    remote = _update_remote(repo)
    repo.remote(remote).fetch(branch)
    url = repo.remote(remote).url.rstrip("/").removesuffix(".git")
    remote_commits = list(repo.iter_commits(f"HEAD..{remote}/{branch}"))
    if remote_commits:
        return remote_commits, url, True
    tag = _version_tag(repo)
    local_commits = list(repo.iter_commits(f"{tag}..HEAD")) if tag else []
    return local_commits, url, False


def _changelog(commits: list, url: str) -> str:
    return "\n\n".join(
        f"**#{n}** : [{c.summary}]({url}/commit/{c.hexsha}) 🧙🏻‍♂️ __{c.author}__"
        for n, c in enumerate(commits, 1)
    )


async def _init():
    """Avisa no boot, sem atualizar: a decisão de aplicar é do usuário."""
    try:
        repo = await asyncio.to_thread(Repo)
        commits, url, no_remote = await asyncio.to_thread(
            _pending_commits, repo, repo.active_branch.name
        )
    except Exception as err:
        LOG.warning("Não foi possível verificar atualizações no boot: %s", err)
        return
    if not commits:
        return
    origin = "no remote" if no_remote else "desde a última versão"
    await CHANNEL.log(
        f"**Atualização disponível ({origin}):** {len(commits)} novo(s) commit(s).\n"
        f"Use `{Config.CMD_TRIGGER}update -pull` para aplicar quando quiser.\n\n"
        f"{_changelog(commits, url)}"
    )


@kannax.on_cmd(
    "update",
    about={
        "header": "Verifica atualizações por commit (não por versão)",
        "flags": {
            "-pull": "pull updates",
            "-branch": "Padrão é -master",
            "-pr": "Verifica att dos Plugins Xtras",
            "-prp": "Faz pull das atts do Xtra Plugins",
        },
        "usage": (
            "{tr}update : compara commits com o remote do bot\n"
            "{tr}update -[branch_name] : verifica qualquer branch\n"
            "use -pull para atualizar\n"
        ),
        "examples": "{tr}update -pull",
    },
    del_pre=True,
    allow_channels=False,
)
async def check_update(message: Message):
    """check or do updates, always comparing commits"""
    await message.edit("`Verificando atualizações, por favor aguarde....`")
    if Config.HEROKU_ENV:
        await message.edit(
            "__Hey hey, me parece que você esta usando Heroku, as atulizações por aqui foram desativadas por questões de segurança__\n"
            "__Nâo se precoupe, seu bot será atualizado automaticamente quando o Heroku reiniciar__"
        )
        return
    flags = list(message.flags)
    pull_from_repo = False
    push_to_heroku = False
    branch = "master"
    parts = Config.UPSTREAM_REPO.replace("/", " ").split()
    git_u_n = parts[2] if len(parts) > 2 else ""
    if "pull" in flags:
        pull_from_repo = True
        flags.remove("pull")
    if "push" in flags:
        if not Config.HEROKU_APP:
            await message.err("HEROKU APP : Não foi encontrado!")
            return
        # push_to_heroku = True
        # flags.remove("push")
    if "pr" in flags or "prp" in flags:
        out = _get_updates_pr(git_u_n, branch)
        if "prp" in flags:
            await message.edit("`Atualizando os Plugins...`", log=__name__)
            await runcmd("bash run")
            asyncio.get_event_loop().create_task(kannax.restart())
            return
        await message.edit_or_send_as_file(
            out or "**Plugins Xtra atualizados.**", disable_web_page_preview=True
        )
        return
    if len(flags) == 1:
        branch = flags[0]
    try:
        repo = await asyncio.to_thread(Repo)
        commits, url, no_remote = await asyncio.to_thread(
            _pending_commits, repo, branch
        )
    except GitCommandError as g_e:
        await message.err(f"`{branch}`: {g_e}", del_in=5)
        return
    out = _changelog(commits, url)
    if not (pull_from_repo or push_to_heroku):
        if out:
            origin = "no remote" if no_remote else "desde a última versão"
            change_log = (
                f"**{len(commits)} novo(s) commit(s) ({origin}).\n"
                f"Digite `{Config.CMD_TRIGGER}update -pull` para atualizar\n\n✨ ALTERAÇÕES**\n\n"
            )
            await message.edit_or_send_as_file(
                change_log + out, disable_web_page_preview=True
            )
        else:
            await message.edit("**Seu KannaX ja esta atualizado**", del_in=5)
        return
    if pull_from_repo:
        if no_remote and commits:
            await message.edit(
                f"**{len(commits)} commit(s) desde a última versão já estão no código local.**\n"
                f"`Nada para puxar do remote;` use `{Config.CMD_TRIGGER}restart` se precisar recarregar."
            )
            return
        if out:
            await message.edit("`Novas atualizações encontradas para KannaX, Atualizando...`")
            await _pull_from_repo(repo, branch)
            await CHANNEL.log(f"**Atualização concluida.\n\n✨ ALTERAÇÕES**\n\n{out}")
            if not push_to_heroku:
                await message.edit(
                    "**KannaX foi atualizado!**\n`Reiniciando... Aguarde um pouco!`"
                )
                asyncio.get_event_loop().create_task(kannax.restart(True))
            return
        if push_to_heroku:
            await _pull_from_repo(repo, branch)
        else:
            active = repo.active_branch.name
            if active == branch:
                await message.err(f"ja esta em [{branch}]!")
                return
            await message.edit(
                f"`Moving HEAD from [{active}] >>> [{branch}] ...`", parse_mode="md"
            )
            await _pull_from_repo(repo, branch)
            await CHANNEL.log(f"`Moved HEAD from [{active}] >>> [{branch}] !`")
            await message.edit("`Now restarting... Wait for a while!`", del_in=3)
            asyncio.get_event_loop().create_task(kannax.restart())
    if push_to_heroku:
        await _push_to_heroku(message, repo, branch)


def _get_updates(repo: Repo, branch: str) -> str:
    commits, url, _ = _pending_commits(repo, branch)
    return _changelog(commits, url)


def _get_updates_pr(git_u_n: str, branch: str) -> str:
    pr_up = f"https://github.com/{git_u_n}/KannaX-Plugins"
    try:
        repo = Repo()
        repo.git.fetch(pr_up, branch)
        commits = list(repo.iter_commits("FETCH_HEAD", max_count=15))
    except Exception as err:
        LOG.warning("Falha ao verificar plugins Xtra: %s", err)
        return ""
    return _changelog(commits, pr_up)


def _reset_to_remote(repo: Repo, branch: str) -> None:
    remote = _update_remote(repo)
    ref = f"{remote}/{branch}"
    repo.git.checkout("-f", "-B", branch, ref)
    repo.git.reset("--hard", ref)


async def _pull_from_repo(repo: Repo, branch: str) -> None:
    await FROZEN.drop()
    await asyncio.to_thread(_reset_to_remote, repo, branch)
    await asyncio.sleep(1)


async def _push_to_heroku(msg: Message, repo: Repo, branch: str) -> None:
    sent = await msg.edit(
        f"`Enviando atualizações de [{branch}] para o heroku...\n"
        "isso vai demorar até 5 min`\n\n"
        f"* **Reiniciar** após 5 min usando `{Config.CMD_TRIGGER}restart -h`\n\n"
        "* Depois de reiniciado com sucesso, verifique as atualizações novamente :)"
    )
    try:
        await _heroku_helper(sent, repo, branch)
    except GitCommandError as g_e:
        LOG.exception(g_e)
    else:
        await sent.edit(
            f"**HEROKU APP : {Config.HEROKU_APP.name} esta atualizado em [{branch}]**"
        )


@pool.run_in_thread
def _heroku_helper(sent: Message, repo: Repo, branch: str) -> None:
    start_time = time()
    edited = False

    def progress(op_code, cur_count, max_count=None, message=""):
        nonlocal start_time, edited
        prog = f"**code:** `{op_code}` **cur:** `{cur_count}`"
        if max_count:
            prog += f" **max:** `{max_count}`"
        if message:
            prog += f" || `{message}`"
        LOG.debug(prog)
        now = time()
        if not edited or (now - start_time) > 3 or message:
            edited = True
            start_time = now
            kannax.loop.create_task(sent.try_to_edit(f"{cur_msg}\n\n{prog}"))

    cur_msg = sent.text.html
    repo.remote("heroku").push(
        refspec=f"{branch}:master", progress=progress, force=True
    )
