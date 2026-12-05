# Export templates (sandbox)

Synthetic look-alike Review Checklist (Excel) and Review Record (Word) templates for the export to SVN ([design/cls.md](../../docs/design/cls.md)). They have the client's structure (tabs, merged headers, the Compliance Check group, the Y/N/N/A dropdown, formatting, and the record's sections), but all text is the team's own wording and every name is a stand-in. The client's templates are confidential and never enter this repository.

## Create them

From the repository root, with the backend's environment active:

```
python sandbox/templates/create_templates.py
```

They are written to `~/revview-sandbox/templates`, outside the repository (`--out` picks another folder). The script prints the two settings to give the Application.

## Use them

PowerShell, from `backend/`, before starting the API:

```
$env:REVVIEW_CHECKLIST_TEMPLATE = "C:\Users\<you>\revview-sandbox\templates\synthetic-review-checklist.xlsx"
$env:REVVIEW_RECORD_TEMPLATE = "C:\Users\<you>\revview-sandbox\templates\synthetic-review-record.docx"
```

`REVVIEW_EXPORT_PREFIX` sets the Review Record file name's prefix (default `SYNCO-PRD100`). With either template path unset, review preparation still runs, and Export reports `EXPORT_TEMPLATE_UNAVAILABLE`.

To export into the local SVN sandbox, also set the settings in [../svn/README.md](../svn/README.md).

At handoff, the client points the same two settings at the real templates.
