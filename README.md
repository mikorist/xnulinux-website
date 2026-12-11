# XNULINUX website

Source for [xnulinux.mikorist.com](https://xnulinux.mikorist.com/), the public website of the independent [XNULINUX x86_64](https://github.com/mikorist/xnulinux-x86_64) research project.

**XNU for the PC.** Adapt XNU to the PC, not the PC to the Mac.

This repository contains the website, not the XNU kernel, FKI or Darwin runtime. The engineering repository and its published qualification evidence remain authoritative. XNULINUX is experimental and not an installable operating system.

## Build locally

The generator runs on Linux with Python 3.10 or newer. A release build reads the reviewed public engineering revision over HTTPS. No Node.js, database, external Python packages or root privileges are required.

```sh
python3 build.py
python3 -m http.server 8000 --directory releases/current
```

Open http://localhost:8000/. Set `XNULINUX_OUTPUT` to an alternative build output directory if needed. The generator reads the public `PROJECT-STATE.json`, validates checkpoint and input counts, renders HTML, metadata, RSS, search index, press material and sitemap, checks local links and XML, and switches the current release only after validation. It does not execute downloaded project code. Previous output remains available if the manifest is unavailable or invalid. The local output directory is ignored by Git.

For an offline review, point the same generator at a Git checkout of the engineering repository. It reads regular committed blobs only. Working-tree edits, symlinks and extra files cannot become portal inputs. The result is written under a separate preview directory.

```sh
python3 build.py --preview-from ../xnulinux-x86_64 --output /tmp/xnulinux-site
python3 -m http.server --bind 127.0.0.1 8000 --directory /tmp/xnulinux-site/preview/current
```

The default source for both modes is the reviewed engineering commit in `portal.py`. Before publication, `--preview-commit FULL_COMMIT` selects a committed review candidate for the offline build. A release build checks that public main matches the reviewed commit before constructing a new release. It never uses the local preview. GitHub-only metrics are omitted in an offline preview unless `--preview-metadata FILE` supplies the captured `github` object from a public project summary for the same revision and commit date. For a byte comparison, use the same inputs, repository metrics, analytics setting, previous release history and `SOURCE_DATE_EPOCH` in both runs.

## Search metadata

The generator provides page-specific English titles and descriptions, canonical URLs, Open Graph and Twitter previews, and a Schema.org WebSite/SoftwareSourceCode graph. The sitemap records a lastmod date for newly created pages and observed significant main-content changes; existing pages with no verified change history start without a date. Sync timestamps and pinned-link churn are excluded from the content comparison. No installable runtime or release is implied by the metadata.

## Optional analytics

Analytics are disabled by default. The deployment can set the environment variable `XNULINUX_GA4_ID` to its own GA4 Measurement ID. On the production hostname, the Google tag loads only after explicit opt-in; advertising consent remains denied. Consent can be withdrawn via Analytics settings. The configured ID is rendered into public HTML, not kept in the source repository. Changing the setting invalidates the build fingerprint. Do not commit deployment-specific IDs or private configuration.

## Layout

- `build.py`: static generator and manifest validation
- `portal.py`: pinned GitHub snapshot, statistics and safe Markdown rendering
- `assets/`: CSS, JavaScript and public editorial artwork
- `templates/`: static page content and project mascot

The portal distinguishes the latest published research from the historical CP602 object inventory. Track A (input reproduction), Track B (isolated XNU VM diagnostics), and Track C (hosted integration) have independent evidence and qualification gates. The standalone summary prefers the current published standalone field, with a fallback to older functional evidence. No unpublished internal checkpoint is used.

The production site checks the public manifest, pinned main commit and public GitHub statistics every 15 minutes. It regenerates the site only when its input fingerprint changes (or when XNULINUX_FORCE_BUILD=1 is set). Public documentation is mirrored from that same immutable commit. The built-in Markdown renderer supports common headings, links, tables, lists and code blocks; reviewed donation blocks become ordinary links and reviewed Mermaid disclosures remain expandable as source. Other raw HTML stays escaped; a build-time visible-markup check rejects unhandled tag-like prose instead of publishing broken pages. Complex Markdown remains available via the original source link. Run the renderer and source admission regressions with `python3 -m unittest discover -v`. GitHub API failure preserves the previous validated build. No secrets or remote code execution are needed.

RSS and Atom preserve up to 30 observed public checkpoint entries. The feed uses the public commit timestamp, not an invented test or release date. Star, fork, commit and contributor figures come from the public GitHub API and may lag. No package is published by this website generator. Private deployment configuration, credentials, TLS keys and unpublished research are not included.

## Production updates

After the owner publishes the engineering revision, check its full commit ID against PUBLIC_CONTENT_COMMIT. The fifteen-minute sync refreshes the reviewed public data. A changed engineering tip requires another review. If GitHub is unavailable, the manifest is invalid or any source or template fails validation, the existing current release remains active. After the owner publishes a reviewed website revision, deploy the complete exact public tree through the existing operator workflow. Retire obsolete generator inputs from the active directory while preserving rollback material. Keep deployment paths and settings in environment variables such as `XNULINUX_OUTPUT`, so the deployed generator matches the reviewed source.

Verify the kernel manifest and its `source_commit`, the deployed website revision or file hashes, and the resulting `build_fingerprint` against the corresponding reviewed inputs. Fingerprints include the manifest, GitHub metadata, website files and analytics setting; compare matching inputs. Run the normal systemd site build and confirm its terminal result. Check the served summary and expected content on the homepage, current report and Handbook. HTTP 200 or a new manifest alone does not prove a complete deployment. Record public source publication and production verification separately.

## AI Kernel Engineering Handbook

The website contains a self-contained introductory handbook at /handbook/. The complete engineering recipes and agent prompts belong in the kernel repository WORKING_FOLDER when reviewed and published. Keep the website introduction useful on its own and consistent with the current public qualification.

## Contributing

Website corrections and accessibility improvements belong here. Kernel development, hardware tests and technical qualification belong in the main [XNULINUX repository](https://github.com/mikorist/xnulinux-x86_64). Do not represent a scoped test as complete platform support or imply affiliation with Apple. Preserve upstream attribution and distinguish research goals from demonstrated results.

The public catalog in `portal.py` records the size and SHA256 of every approved template and static asset. Review modified source bytes and their notices before updating that catalog. The generator assembles pages and the press kit from the same validated bytes. The website carries source, documentation and reviewed artwork. Proprietary Apple software is an external user input and stays out of the site, media kit and release pipeline. See the [canonical distribution policy](https://github.com/mikorist/xnulinux-x86_64/blob/main/LICENSES/README.md).

Agent-created commits use the explicit agent identity in the [project publication policy](https://github.com/mikorist/xnulinux-x86_64/blob/main/WORKING_FOLDER/PUBLICATION.md). Owner review and push remain separate; preserve existing author attribution and published history.

## Editorial voice

Write like a Unix hacker explaining the work to another curious human. Use plain American technical English, direct verbs, actual reasons and restrained dry humor. Keep the distinction between goals and demonstrated results. The monograph is the engineering story; the reports are the evidence. No invented anecdotes, slogans in place of evidence, corporate copy or imitation of a named writer.

## Attribution

XNULINUX x86_64 is derived from [AFK-surf/xnulinux](https://github.com/AFK-surf/xnulinux). The project mascot is copied from the x86_64 project's public source tree. XNU, Darwin, Intel and AMD references identify their respective technologies and owners. The project is independent and not affiliated with Apple Inc.

Website code and text are distributed under the MIT license; see LICENSE. The project mascot and editorial artwork are excluded from that blanket grant; see ASSETS.md.

<p align="center">
  <sub>Support the maintainer via the existing <a href="https://diyaudio.rs/">diyAudio.rs</a> donation button. Thank you!</sub>
</p>
<p align="center">
  <a href="https://www.paypal.com/cgi-bin/webscr?cmd=_s-xclick&amp;hosted_button_id=AEXH39XRNHZQ2&amp;currency_code=EUR"><img src="https://img.shields.io/badge/PayPal-donate-0070BA?logo=paypal&amp;logoColor=white" alt="Donate via PayPal"></a>
</p>
