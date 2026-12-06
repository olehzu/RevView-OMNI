// Keep native control markup in shared primitives so feature views inherit their states.
const replacements = new Map([
  ["button", "Button"],
  ["input", "TextInput"],
  ["select", "Select"],
  ["textarea", "TextArea"],
]);
const nativeInputTypes = new Set(["checkbox", "radio", "file", "hidden"]);

function isNativeInput(attributes) {
  const type = attributes.find(
    (attribute) =>
      attribute.type === "JSXAttribute" && attribute.name.name === "type",
  )?.value;
  const literal =
    type?.type === "JSXExpressionContainer" ? type.expression : type;
  return literal?.type === "Literal" && nativeInputTypes.has(literal.value);
}

export default {
  meta: { name: "revview-ui" },
  rules: {
    "use-shared-controls": {
      meta: { schema: [] },
      create(context) {
        return {
          JSXOpeningElement(node) {
            if (node.name.type !== "JSXIdentifier") return;
            const tag = node.name.name;
            const component = replacements.get(tag);
            if (
              component &&
              !(tag === "input" && isNativeInput(node.attributes))
            ) {
              context.report({
                node: node.name,
                message: `Use ${component} from src/ui for <${tag}>.`,
              });
            }
          },
        };
      },
    },
  },
};
