[简体中文](connect-instagram.md) · **English** · [한국어](connect-instagram.ko.md) · [README](../README.en.md)

# Instagram comments on your own media

Implemented, awaiting live verification. Review interactions only. Scores measure text against task rules. Neither comments nor approval grant marketing consent. Continue only with permission to process nonpersonal content. The desk and MCP cannot connect or access credentials.

## Login and app

1. Sign in to [Meta for Developers](https://developers.facebook.com/apps/) and register as a developer. Use a public Business or Creator account you own or manage. With an app role and only that account, Standard Access generally suffices without App Review. Complete any phone, two-factor or business checks yourself. Publishing or serving external accounts can require business verification and review and is out of scope.

2. Create App → Other → Business → App name / Contact email → Create app → Instagram → Set up → API setup with Instagram business login → Add account → Instagram Login → Generate token.

3. Labels may vary, including API setup with Instagram login. Verify the account and `instagram_business_basic`, `instagram_business_manage_comments`. Dashboard tokens normally last 60 days. The latter permission can manage comments. This reader only sends GET. Stop on any account, permission or purpose mismatch. Leave publishing and messaging off.

## Local credential

Paste only at the hidden prompt for this process. Use a private terminal without recording. Keep secrets out of chat, models, arguments and environment variables. Optional macOS Keychain commands below save, check presence or delete. Run only the one you need.

<!-- example: instagramKeys -->
```sh
python3 -I -S -B browser/connect.py instagram save
python3 -I -S -B browser/connect.py instagram status
python3 -I -S -B browser/connect.py instagram delete
```

The system prompts on save and existing items are never overwritten. Append `--keychain` to a read and choose Allow each time. Avoid Always Allow. Revoke at the provider separately.

Each online `--run` starts with a new preview. Check scope and rights, paste that run’s `scope_digest`, then enter the credential at the hidden prompt. Earlier previews cannot be reused. Separate journals under `~/.rune-reads/` hold operator code, time, digest and outcome only. Wait at least 60 seconds after success. Stop for at least 24 hours after failure and investigate. Network time is capped at 30 seconds per run. Each request has 15 seconds and 64 KiB, with no redirects or retries. Never switch logs or proxies to bypass a stop.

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

[Access](https://developers.facebook.com/documentation/instagram-platform/overview) · [Setup](https://developers.facebook.com/documentation/instagram-platform/create-an-instagram-app) · [Token](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/get-started) · [Graph version](https://developers.facebook.com/docs/graph-api/guides/versioning/) · [Meta Postman](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api) · [Media](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media) · [Owner](https://developers.facebook.com/documentation/instagram-platform/reference/instagram-media) · [Comments](https://developers.facebook.com/documentation/instagram-platform/comment-moderation) · [Pagination](https://developers.facebook.com/docs/graph-api/results)
