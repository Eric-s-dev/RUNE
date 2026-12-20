[简体中文](connect-instagram.md) · **English** · [한국어](connect-instagram.ko.md) · [README](../README.en.md)

# Instagram comments on your own media

Windows pending verification. Native title reading, the WebKit demo and Keychain require macOS. Windows disables account connections and live TED searches because the POSIX total timeout is unavailable. Practice offline with `python3 -I -S -B browser/ted_search.py --demo`.

Implemented, awaiting live verification. Review interactions only. Scores measure text against task rules. Neither comments nor approval grant marketing consent. Continue only with permission to process nonpersonal content. The desk and MCP cannot connect or access credentials.

## Login and app

1. Sign in to [Meta for Developers](https://developers.facebook.com/apps/) and register as a developer. Use a public Business or Creator account you own or manage. With an app role and only that account, Standard Access generally suffices without App Review. Complete any phone, two-factor or business checks yourself. Publishing or serving external accounts can require business verification and review and is out of scope.

2. Create App → Other → Business → App name / Contact email → Create app → Instagram → Set up → API setup with Instagram business login → Add account → Instagram Login → Generate token.

3. Labels may vary, including API setup with Instagram login. Verify the account and `instagram_business_basic`, `instagram_business_manage_comments`. Dashboard tokens normally last 60 days. The latter permission can manage comments. This reader only sends GET. Stop on any account, permission or purpose mismatch. Leave publishing and messaging off.

## Local credential

Only use hidden input for the current process in a private terminal. Keep it out of recordings and models. The macOS `security -w` prompt uses `getpass(3)`. The local manual lists a 128-character limit, which risks truncation. Both `instagram save` and `--keychain` are disabled. The commands below only check and delete old entries. Revoke separately at the provider.

<!-- example: instagramKeys -->
```sh
python3 -I -S -B browser/connect.py instagram status
python3 -I -S -B browser/connect.py instagram delete
```

Meta errors expose a fixed category and valid numeric `code` and `error_subcode` only. Code 190 usually indicates an invalid or expired credential. Subcodes 459 and 464 require user verification. Stop on missing permissions or app restrictions. Diagnostics show known field names and types without values. Only creators may receive owner. Missing or mismatched ownership stops the batch. The v27.0 reference lists REELS under media_product_type. The only documented media_type values are IMAGE, VIDEO and CAROUSEL_ALBUM.

Missing or blank text, web barrier phrases and unsafe text are skipped individually and counted by category in `skipped`. Sensitive text including contact details counts toward `blocked`. Unrequested identity fields stop the entire batch.

Each online `--run` starts with a new preview. Check scope and rights, paste that run’s `scope_digest`, then enter the credential at the hidden prompt. Earlier previews cannot be reused. Separate journals under `~/.rune-reads/` hold operator code, time, digest and outcome only. Check `next_allowed_at` for the next permitted time with zone. Allow at least 60 seconds after success, invalid credentials, local validation failures, field or parameter mismatches, network errors, timeouts or 5xx. Three consecutive recoverable failures, a refusal, restricted application, challenge, rate limit, redirect or unknown upstream error require at least 24 hours. Investigate and confirm again manually. Network time is capped at 30 seconds per run. Each request has 15 seconds and 64 KiB, with no redirects or retries. Never switch logs or proxies to bypass a stop.

## Choose media and import

Run from the repository root. The first command only previews. The second starts interactive confirmation. Use UTC time and type to identify one unpromoted post, then copy its `media` digest. Boosted posts can include ad comments. Stop if uncertain.

<!-- example: igMedia -->
```sh
python3 -I -S -B browser/connect.py instagram media
python3 -I -S -B browser/connect.py instagram media --run
```

Example for a fresh GEO task in the default store. Skip creation for an existing task and substitute its name. The second line only sets retention locally. Review and enter `plan_id`. Skip it for existing 1–30 day policies. For longer periods use a new task or carefully shorten the policy. Replace `MEDIA_DIGEST` and wait at least 60 seconds after a successful read before line three. Check the local preview and purpose, then paste the new import plan digest or press Enter to cancel. Export is empty before approval.

<!-- example: igImport -->
```sh
python3 -I -S -B run.py --operator local create igreview geo
python3 -I -S -B browser/connect.py instagram retention --task igreview --run
python3 -I -S -B browser/connect.py instagram comments --task igreview --media MEDIA_DIGEST --run
python3 -I -S -B run.py --operator local desk igreview --allow-review
python3 -I -S -B run.py export igreview
```

Exit the desk with Ctrl+C. Use source `instagram_interaction` for local review only. Follow [withdrawal](intake.en.md) with the record’s `source_id` as submission_ref and withdrawn as permission. Expiry hides records. Preview and confirm [erasure](lifecycle.en.md) for expired and withdrawn rows. Handle prior exports separately. Provider deletions do not sync automatically.

## Scope and revocation

Each read checks /me and owner. Media and top-level comments are each capped at two pages of 20. Listing uses up to three requests, comments up to five. Only after cursors are used. Request comment ID, time and text only, excluding author and replies. Contact checks are incomplete. Cancel on personal details. Meta examples show Bearer authentication. These specific Instagram Login endpoints remain unverified. No URL credential fallback.

To revoke, open [Instagram](https://www.instagram.com/) settings → Website permissions → Apps and websites → Active → app → Remove. Also remove the account in the dashboard under Instagram setup or App Roles. Labels may vary. Verify that access is gone.

[Access](https://developers.facebook.com/documentation/instagram-platform/overview) · [Setup](https://developers.facebook.com/documentation/instagram-platform/create-an-instagram-app) · [Token](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/get-started) · [Graph version](https://developers.facebook.com/docs/graph-api/guides/versioning/) · [Meta Postman](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api) · [Media](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media) · [Owner](https://developers.facebook.com/documentation/instagram-platform/reference/instagram-media) · [Comments](https://developers.facebook.com/documentation/instagram-platform/comment-moderation) · [Pagination](https://developers.facebook.com/docs/graph-api/results) · [Meta errors](https://developers.facebook.com/docs/graph-api/guides/error-handling/) · [Limits](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/) · [Apple SecurityTool](https://github.com/apple-oss-distributions/Security/blob/main/SecurityTool/macOS/keychain_add.c)
