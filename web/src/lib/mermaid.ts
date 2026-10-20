let initialized = false;
let renderCount = 0;

export async function renderMermaid(source: string): Promise<string> {
  const mermaid = (await import("mermaid")).default;
  if (!initialized) {
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: "strict",
      theme: "default",
      fontFamily: "Helvetica, Arial, sans-serif",
    });
    initialized = true;
  }
  const id = `kivora-mermaid-${++renderCount}`;
  const result = await mermaid.render(id, source);
  return result.svg;
}
