# AI summaries and tags
The `ai` step generates the one-sentence addon summary exported as `ai.summary` and the addon tags
exported as `ai.tags`, picked from the vocabulary hard-coded in `AiTagVocabulary`. It is the only step
that spends money, so it is separate from `download`: it reads the snapshots already in `history/`,
builds a prompt from the addon title, the AnkiWeb description and the GitHub README, and
writes every answer to `history/<date>/1-raw/4-ai/ai-cache.jsonl`. `parse` then reads that cache
offline and attaches the summaries and tags to the dump; an addon with no cached answer simply gets
no summary or tags, and `parse` logs how many answers were missing (two per addon, plus the repo
choice, fork and forum checks below where they apply).
The step works on 50 addons at once, so up to 50 AI requests are in flight.

An addon's GitHub repo comes from a `GitHubUrl` override or the Contact Author button when it has one.
Otherwise every repo its description links is a candidate, and the one candidate whose README,
description, homepage or manifest homepage mentions the addon id wins (`self_reference`). When none or
several do, one request shows the AI the addon page and the candidates and asks for the repo that holds
the addon's source code, answered as `owner/repo` or `none`. `none` leaves the addon without GitHub
data; a chosen repo exports `github.repo_source` as `ai`. With no cached answer the most-linked repo
is kept, as `most_linked`. The README the summary and tag prompts read is the chosen repo's, so this
answer comes first.

For an addon whose description or README links other catalog addons, one more request asks which one
of them, if any, the addon is a fork of. When that answer names a parent, the same prompt is asked
again of `ai.fork_verify_model` (`deepseek-v4-pro` by default), and the stronger model's answer is
final. Only a few hundred answers per snapshot name a parent, so this costs little. It is skipped when
the addon is a GitHub fork that already decides the parent, because `parse` then ignores the AI
answer. Set `fork_verify_model: false` to keep the first answer.

An addon page links its Anki Forum topic in one of three ways: an `AnkiForumUrl` override, the
Contact Author button, or a forum link in the description. The first two are the author's or our own
choice. A description link is often just a reference, such as a bug report the addon fixes or another
addon's thread. So for a topic that comes only from the description, one more request shows the AI the
addon's title and description, the link texts, and the cached topic: its title, its creator, the first
post and up to three posts that link the addon. It asks whether this is the addon's own topic, meaning
the addon is announced or supported there. A `no` drops the topic, so the addon has no forum data. A
`yes` exports `forum.topic_source` as `ai`. With no cached answer the topic stays, as `most_linked`.

An addon that still has no topic may have one its page does not link. `download` saves the topics of the forum's
Add-ons category, and authors who don't link the forum from AnkiWeb often link AnkiWeb from their forum post.
`AnkiForumLinkMatcher` takes every topic whose first post links an addon without a topic. The topic is attached with
no request when its first post links only this addon, the title is not a question, and the post is by a known forum
user of the addon's author group: the creator of a topic one of its addons links from the Contact Author button or an
override, or the owner of one of its GitHub repos. Otherwise one more request with its own instructions asks whether
the topic is the addon's own, trying the author's topics first and stopping at the first `yes`. Both export
`forum.topic_source` as `topic_link`; a `no` or no cached answer attaches nothing.

Some first posts name an addon by its AnkiWeb code instead of linking it, such as a support topic an author keeps for
several addons ("AnkiWeb code 1325171975"). `AnkiForumLinkMatcher` also takes the codes of addons without a topic from
the first post's text, but only after a cue word (`code`, `ID` or `AnkiWeb`) and only when the title is not a
question: error reports often paste the ids of every installed addon. A code the post also links counts as a link.
These candidates come after the link candidates, follow the same no-request rule, and otherwise ask
`verify_topic_code`, with its own instructions and the addon's code at the top of the prompt, so the other forum
prompts and their cached answers stay unchanged. Both export `forum.topic_source` as `topic_code`. One topic can be
attached to every addon it names.

Some addons link their support topic only from their own code, such as a "report a bug" menu item.
`PackageForumLinks` reads the forum links in the text files of the addon's newest package (the newest file of its
highest branch), and the links to Add-ons category topics become candidates, the most linked first. Code also links
development threads (porting notes, API questions, Anki bug reports), so every candidate costs one more request with
its own instructions, showing the file and the text around each link, until the first `yes`. A `yes` exports
`forum.topic_source` as `package_link`; a `no` or no cached answer attaches nothing.

The addons still without a topic go on to the titles: `AnkiForumTitleMatcher` matches the category topics not yet
attached to addon titles, dropping question-like
titles unless they carry a support marker such as `[Official thread]`. A marked topic with no close match gets a
shortlist of the 3 closest addons. Each candidate costs one more request with its own instructions, which ask
whether the topic is the addon's own despite the missing link, trying marked topics first and stopping at the
first `yes`. A `yes` exports `forum.topic_source` as `title_match`. A `no` or no cached answer attaches nothing.

The cache key is a hash of the model and the whole prompt, system prompt included, so editing a
prompt template or `ai.readme_max_chars` invalidates every entry. Summaries and tags use different
prompts, so editing the tag vocabulary re-buys only the tag answers. The key holds no addon id or date, so an
unchanged prompt has the same key in every snapshot: the step loads a shared index from *all*
snapshots' caches and reuses any answer already bought anywhere in the history, copying each hit into
the current snapshot's cache file. A steady-state run only pays for addons whose text actually moved,
and re-running `ai` for an older snapshot, or reverting a prompt change, costs nothing.

A blank summary answer is never cached, and a blank one already in a cache counts as a miss, so the next `ai` run
asks again: a summary is always one sentence, so a blank one is a failed request (Review Auto Sync kept an empty
summary bought on 2026-10-21 until this rule). A blank tag answer is cached like any other, because "no tag fits"
is a valid answer.

`1-raw/` is bundled into `raw.zip` and published, so the cache is part of the public dataset. That is
what lets `init` restore it on a fresh machine. Each line holds the model, the answer and a SHA-256
of the prompt; the prompt text itself is not stored.

A changed prompt needs every snapshot, so run the step without `-d`
([Snapshot date](pipeline.md#snapshot-date--d)):

```bash
anki-addons-dataset ai   # watch the per-snapshot hit/miss counts
```

## DeepSeek peak hours
Against the default DeepSeek endpoint, `ai` refuses to run during DeepSeek's peak hours
(01:00-04:00 and 06:00-10:00 UTC, Monday through Friday), when the rate is double the off-peak
one, and fails with an error naming the peak hours and the next off-peak window in the local
timezone. Chinese public holidays are ignored: they only turn peak hours into off-peak ones, so the
check never lets a peak-rate request through.

`--ignore-peak-hours` switches the check off for one run, which then may bill the peak rate. It works with any step,
`all`, `daily`, `monthly`, `auto` and `reprocess` included, and covers the AI check of `info` too:

```bash
anki-addons-dataset ai --ignore-peak-hours
```

There is no configuration file key for it, so the peak rate is always a choice made for a single run. The
integration tests also skip the check (`check_peak_hours=False` in `tests_integration/conftest.py`), so they run at
any hour and may bill the peak rate.
