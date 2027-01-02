Read [PROJECT.md](PROJECT.md) for the family journal’s current status and decisions.
When a change affects the website, grouping rules, import workflow, or publishing status, update the relevant prose and next steps in that guide in the same change.
The default family library refresh owns the section between the family-summary markers. Leave those markers intact and keep manual notes outside them.

For media or deployment work, read [scripts/MEDIA_PUBLISHING.md](scripts/MEDIA_PUBLISHING.md) first. Preserve family captions, activity titles, and recorded coordinates. A photo release uses the verified CloudFront build. An ordinary maps-only rebuild omits those photos. Check the exact proposed Git changes, keep private files out of Git, and verify the live page after deployment.

## Working on John and Susan’s journal

1. Start with the [checkout and release instructions](README.md). Check the branch, working tree, and upstream before editing. Preserve concurrent changes. A fresh clone can test the published site. Regenerating it needs the private inputs described there.
2. For new Strava files, use the [monthly refresh](README.md#monthly-refresh-on-the-mac). Report changes in visits, routes, shared outings, media, and review items. Keep both recordings and both sets of photos when combining an outing. Confirm the new trip is in the intended gallery before calling it published.
3. For design or content, follow the [source guide](README.md#updating-the-site). Edit sources first. Keep established trip links, John and Susan’s names, and family wording. Check the changed flow at phone and desktop widths, including Back and reloading a direct link.
4. Run [verification](README.md#verification). Distinguish a local preview, a pushed commit, and a verified deployment in the handoff. If publication was requested, report the commit, Pages result, live checks, and any remaining gaps. Otherwise leave the release ready for review.
