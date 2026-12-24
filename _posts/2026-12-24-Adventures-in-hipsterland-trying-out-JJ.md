---
layout: post
title: "Adventures in hipsterland: trying out JJ"
tags: [git, productivity]
---

Jujutsu is a new take on version control that has been getting a lot of
attention lately. It's designed to be more modern and user-friendly compared
to traditional VCS clients, with a focus on speed and simplicity (also written
in Rust). JJ proposes a new workflow that is meant to be more intuitive and less
error-prone than git, with a focus on making it easier to manage branches and
commits. JJ includes a git backend, and that's what ties it back to the
traditional VCS world.

The best guide I found for getting started is [Steve Klabnik's
tutorial](https://steveklabnik.github.io/jujutsu-tutorial/introduction/what-is-jj-and-why-should-i-care.html)
and I also attended [jj con
2026](https://www.youtube.com/watch?v=buLvWZS1P20&list=PLD4pL2IO36cM) online. I
am by no means a Jujutsu expert, and I even ended up reverting back to git. What
follows is a summary of what ultimately tipped me over.

## My workflow and how I use git

I use git with a branchless workflow. I behave like Linus: I have my tree, which
is just master, and I quite frequently rebase all the commits that sit on top of
`origin/master`. When I dispatch an LLM, the way I review its changes is by
adding (atomic) commits on top of my tree. I have two main use cases:

- One of the advantages is that I can test my changes in a single
branch which helps with cases where you merge two changes that are individually
correct but together break the build. This is mostly at work where we use a PR
based workflow and keeping track of what changed where is a pain. Not to mention
when you have to fixup and squash so as to satisfy your reviewer and make their
task easy.

{% include jj-one-tree.svg %}

- When I have a change to my editor that I already depend on but want to
"upstream". If I am satisfied with it, I don't need to wait for it to be approved
and merged to keep using it. I carry the commit on top of my tree and rebase
until it's merged. And then when rebasing, git automatically skips the already
merged commits.

{% include jj-upstream.svg %}

I also have a script that turns one commit, or a range of commits, from my local
master into a pull request without leaving master:

```sh
git pr <branch-name> <first-commit> [<last-commit>]
```

Here it is (you need git 2.53 or newer for `git replay` to update the branch by
itself):

```sh
#!/bin/sh
set -eu

if [ $# -lt 2 ] || [ $# -gt 3 ]; then
    echo "usage: git pr <branch-name> <first-commit> [<last-commit>]" >&2
    exit 2
fi

branch=$1
first=$(git rev-parse --verify "$2^{commit}")
last=$(git rev-parse --verify "${3:-$2}^{commit}")

git merge-base --is-ancestor "$first" "$last"

git fetch origin master
git branch -f "$branch" "$last"
git replay --onto origin/master "$first~1..$branch"
git push --force-with-lease origin "$branch"
gh pr view "$branch" >/dev/null 2>&1 || gh pr create --head "$branch" --fill
```

The basic reason I want to do that is that it makes tracking several PRs very
easy. Also I don't have to fiddle with cherry-picks and such.

Now, this is close to how JJ works by default, so on paper it should have been a
perfect fit. But git gets more out of my way than JJ.

## Why I ultimately reverted back to git

The following are the reasons I ultimately decided to revert back to git after
trying out Jujutsu.

### Merge conflicts

In jj the merge conflicts can be deferred to later. That is a great feature,
unfortunately not very useful in the age of LLMs. Whenever I would rebase and
hit a merge conflict I will dispatch a lightweight model like Sonnet or whatever
to resolve the merge conflict. That killed a lot of the value of deferring merge
conflicts to later. They are now cheap to resolve, so I ended up just resolving
them right away. Combined with [git
rerere](https://git-scm.com/book/en/v2/Git-Tools-Rerere), deferring them gains me
very little.

### Saving content before each jj command

When you run a command in jj, most of the time it saves the content of the
working directory first. This is a great feature, but I don't want automatic
snapshots. It also means that if you make a mistake and want to go back to a
previous state, you have to use the `jj undo` command, which goes back one
operation at a time. So if I ran many jj commands while experimenting, I have to
undo them one by one, or dig through `jj op log` to find the operation I want to
restore. This can be a bit cumbersome when in git I would just `git reset --hard`
and move on. And ultimately I want the VCS to get out of my way.

### No Jujutsu native forge

This one is a bit self-explanatory. I use Github, and Github only knows about
git. JJ can push to it and fetch from it, but only through its git backend.

### The final boss: Magit

Magit is the reason one of the first things I install on a new computer is
Emacs. It is that good. I am willing to forfeit the nice integration of
$EDITEURDUJOUR in order to use that to interact with git. I also use it to
interact with Github, pull requests included. There is no built-in support for
pull requests in Jujutsu, and there is simply nothing that comes close to Magit
in the JJ world. That is a deal breaker for me.
