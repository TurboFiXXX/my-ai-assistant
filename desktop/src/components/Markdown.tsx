import React from "react";

function renderInline(line: string): React.ReactNode {
  return line.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((token, i) => {
    if (token.startsWith("**") && token.endsWith("**")) return <strong key={i}>{token.slice(2, -2)}</strong>;
    if (token.startsWith("`") && token.endsWith("`")) return <code key={i}>{token.slice(1, -1)}</code>;
    return token;
  });
}

export function Markdown({ text }: { text: string }) {
  const blocks = text.split(/```([\s\S]*?)```/g);
  return (
    <>
      {blocks.map((block, i) => {
        if (i % 2 === 1) return <pre className="code" key={i}>{block.trim()}</pre>;
        return (
          <React.Fragment key={i}>
            {block.split("\n").map((line, j) => (
              <React.Fragment key={j}>
                {j > 0 && <br />}
                {renderInline(line)}
              </React.Fragment>
            ))}
          </React.Fragment>
        );
      })}
    </>
  );
}
