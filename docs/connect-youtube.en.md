[简体中文](connect-youtube.md) · **English** · [한국어](connect-youtube.ko.md) · [README](../README.en.md)

# YouTube public video connection check

Windows pending verification. Native title reading, the WebKit demo and Keychain require macOS. Windows disables account connections and live TED searches because the POSIX total timeout is unavailable. Practice offline with `python3 -I -S -B browser/ted_search.py --demo`.

Implemented, awaiting live verification. Local project owner check only. One videos.list request verifies public status for one specified video. No comments, authors, lists, scoring, merging or export. Skip this setup if your only goal is prospecting.

## Terms of use and privacy policy

RUNE uses YouTube API Services. By using it you agree to be bound by the [YouTube Terms of Service](https://www.youtube.com/t/terms). See the [Google Privacy Policy](https://policies.google.com/privacy). Accept before running or saving a key. Use only your dedicated project key. Google receives the video ID, key, client headers and network address. Public status is checked in memory. No OAuth, login credentials, cookies, advertising or other third-party services. Only the audit metadata below persists locally without automatic deletion, plus optional Keychain storage. The local operator handles local data and deletion requests. Do not offer this tool to other users or share projects.

## Owner setup

1. Sign in to [Cloud Console](https://console.cloud.google.com/) with your Google account. Select the single project dedicated to this client. Only if missing, use the project selector → New Project → Create. Phone, two-factor or organization admin checks may apply. Stop at billing or quota purchases.

2. [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com) → Enable → [Credentials](https://console.cloud.google.com/apis/credentials) → Create credentials → API key → Edit → API restrictions → Restrict key → YouTube Data API v3 → Save.

3. Labels may vary. Restrict source IP where feasible. Check restrictions and copy the key. Never provide a login password. To revoke, select this key in Credentials → Delete, confirm and verify deactivation. Leave unrelated keys alone.

## Local credential

Paste only at the hidden prompt for this process. Use a private terminal without recording. Keep secrets out of chat, models, arguments and environment variables. Optional macOS Keychain commands below save, check presence or delete. Run only the one you need.

<!-- example: youtubeKeys -->
```sh
python3 -I -S -B browser/connect.py youtube save
python3 -I -S -B browser/connect.py youtube status
python3 -I -S -B browser/connect.py youtube delete
```

The system prompts on save and existing items are never overwritten. Append `--keychain` to a read and choose Allow each time. Avoid Always Allow. Revoke at the provider separately.

Each online `--run` starts with a new preview. Check scope and rights, paste that run’s `scope_digest`, then enter the credential at the hidden prompt. Earlier previews cannot be reused. Separate journals under `~/.rune-reads/` hold operator code, time, digest and outcome only. Check `next_allowed_at` for the next permitted time with zone. Allow at least 60 seconds after success, invalid credentials, local validation failures, field or parameter mismatches, network errors, timeouts or 5xx. Three consecutive recoverable failures, a refusal, restricted application, challenge, rate limit, redirect or unknown upstream error require at least 24 hours. Investigate and confirm again manually. Network time is capped at 30 seconds per run. Each request has 15 seconds and 64 KiB, with no redirects or retries. Never switch logs or proxies to bypass a stop.

Replace `VIDEO_ID_HERE` with an 11-character public video ID. Run from the repository root one line at a time. The first line only previews. On the second, type YES to accept the terms and privacy policy, then review the digest and follow the prompts.

<!-- example: ytCheck -->
```sh
python3 -I -S -B browser/connect.py youtube check --video VIDEO_ID_HERE
python3 -I -S -B browser/connect.py youtube check --video VIDEO_ID_HERE --run
```

## Why prospecting is excluded

Public comments are technically accessible with a project key. Policies III.A, III.D.1, III.E.2, III.E.4.d/h, III.I, III.L and the guide constrain personal data collection, aggregation, cross-source merging, derived metrics and harassment. Temporarily stored Non-Authorized Data must be deleted or refreshed within 30 calendar days. The guide allows some simple YouTube-only calculations. No special analytics approval is presumed. We found no blanket ban on standalone comment display. Cross-source prospect scoring conflicts with these rules, so this check omits comment text entirely. Both list methods cost one unit per request. Relevant endpoints share a default 10,000 daily units, subject to project settings.

[Policies](https://developers.google.com/youtube/terms/developer-policies) · [Guide](https://developers.google.com/youtube/terms/developer-policies-guide) · [videos.list](https://developers.google.com/youtube/v3/docs/videos/list) · [commentThreads.list](https://developers.google.com/youtube/v3/docs/commentThreads/list) · [Quota](https://developers.google.com/youtube/data/determine_quota_cost) · [Key header](https://cloud.google.com/docs/authentication/api-keys-use) · [API errors](https://developers.google.com/youtube/v3/docs/core_errors) · [YouTube errors](https://developers.google.com/youtube/v3/docs/errors)

Only fixed error categories, valid numeric codes and recognized `reason` values appear. For example, keyInvalid indicates an invalid project key and quotaExceeded indicates exhausted quota.
