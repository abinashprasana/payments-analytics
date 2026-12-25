/** The only path a question can take. Raw SQL stops at the query registry. */
export function McpFlow() {
  return (
    <figure className="mcp-flow">
      <span className="mcp-flow__track" aria-hidden="true"><i /><i data-tone="broken" /></span>
      <ol>
        <li><strong>Claude</strong><span>Asks in plain English</span></li>
        <li><strong>MCP server</strong><span>Three read-only tools, every call logged</span></li>
        <li className="is-gate">
          <strong>Query registry</strong>
          <span>The same gate the workbench uses</span>
          <span className="mcp-flow__refused">Refused here: raw SQL, unknown queries, extra arguments</span>
        </li>
        <li><strong>The data</strong><span>In memory, rebuilt at every start</span></li>
      </ol>
      <figcaption>The server can&apos;t write queries. Claude can only run the ones that are already there.</figcaption>
    </figure>
  );
}
