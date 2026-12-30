# Content and media audit (before posting or updating)

Use this checklist for each new or revised PDF, figure, dataset, code example, slide or video. This is an internal maintenance checklist, not a claim of legal clearance.

- [ ] **Ownership and permission:** Confirm that the authors, institution, sponsor or other rights holders permit posting. Obtain any co-author approvals and check confidentiality, patent and collaboration obligations before uploading.
- [ ] **PDF version:** Confirm the exact version (preprint, author-accepted manuscript, technical report or version of record) and the venue's current policy and signed copyright agreement. Do not upload a restricted publisher-formatted final PDF; link to the publisher instead. Open-access final versions require the applicable license.
- [ ] **Notices and citation:** Include any required copyright wording, version label, attribution, embargo and citation/link to the version of record on the actual document or initial display, not merely in the website footer. Verify separately for each version.
- [ ] **Figures and media:** Use original material, licensed material with required credits, or documented permission. Citation alone is not permission. Check adapted/redrawn figures, photographs, diagrams, logos, screenshots, video, fonts and software libraries; retain evidence of licenses.
- [ ] **Research data and privacy:** Remove confidential review details, unpublished third-party data, identifying metadata and private contact information; verify permissions for photos and data. Review the actual PDF and its embedded metadata.
- [ ] **Code:** Verify file/repository licenses and third-party notices. Only apply a new open-source license to code that is owned and authorized for licensing. Do not apply a blanket license covering papers, notes or co-authored materials.
- [ ] **Access:** A public but unlisted direct PDF or a robots.txt restriction is not access control and cannot guarantee exclusion from plagiarism checks, mirrors or search indexes. Use genuinely private access for material that must not be disclosed. A publishing gate verifies publication, not redistribution rights.
- [ ] **Publication:** Confirm permission for any automatic release before enabling it. Recheck publisher policies when a paper is accepted/published or its status changes; keep a private record of the approval and posting date.
- [ ] **Privacy:** If any new script, embedded media, analytics or form is added, review the privacy notice and any required consent mechanisms. Keep the site's two notice files up to date.

## Maintenance

Edit the root files `disclaimer.html` and `privacy.html` for public notices. The build copies them to the deployed site and the shared footer is applied to HTML pages after generation. The notices do not modify any PDF, publication data, CV or report gate. Review the notices after changes to hosting, analytics or the guide's client-side features.

## Privacy maintenance

- Retain opt-in-only analytics. Check GoatCounter Settings → Data collection → Individual pageviews remains disabled; use aggregate counts only. A source-code change cannot verify this account setting.
- Review outgoing requests and third-party services after adding new features. Keep KaTeX fallback local (vendor license retained); check the privacy notice against deployed features.
- Keep the analytics choice separate from theme and annotation storage. Test fresh browsers, consent withdrawal, and Do Not Track / Global Privacy Control. Never require analytics consent for academic content.
- Preserve existing document and report links. The HTML no-referrer setting does not authenticate restricted PDFs and cannot change the hosting provider's logs.
