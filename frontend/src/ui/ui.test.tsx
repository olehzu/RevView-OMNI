import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { Alert } from "./Alert";
import { Button } from "./Button";
import { Field, TextInput } from "./Field";

it("keeps a loading button non-submitting and unavailable for repeat actions", () => {
  const html = renderToStaticMarkup(<Button loading>Exporting</Button>);
  expect(html).toContain('type="button"');
  expect(html).toContain('aria-busy="true"');
  expect(html).toContain('disabled=""');
  expect(html).toContain("Exporting");
});

it("associates a required field with its visible label, hint, and error", () => {
  const html = renderToStaticMarkup(
    <Field
      label="Finding"
      hint="Describe the issue."
      error="Enter a finding."
      required
    >
      {(control) => <TextInput {...control} />}
    </Field>,
  );
  const id = html.match(/<label for="([^"]+)"/)?.[1];
  expect(id).toBeTruthy();
  expect(html).toContain(`id="${id}"`);
  expect(html).toContain(`aria-describedby="${id}-hint ${id}-error"`);
  expect(html).toContain(`id="${id}-hint"`);
  expect(html).toContain(`id="${id}-error"`);
  expect(html).toContain('aria-invalid="true"');
  expect(html).toContain('required=""');
});

it("announces a dynamic error while leaving static alert examples silent", () => {
  const title = "SVN unavailable";
  expect(
    renderToStaticMarkup(<Alert tone="danger" title={title} />),
  ).not.toContain('role="alert"');
  expect(
    renderToStaticMarkup(
      <Alert tone="danger" title={title} announcement="assertive" />,
    ),
  ).toContain('role="alert"');
});
