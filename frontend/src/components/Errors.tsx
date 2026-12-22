export default function Errors({ messages }: { messages: string[] }) {
  if (!messages.length) return null;
  return <ul className="error" role="alert">{messages.map((m) => <li key={m}>{m}</li>)}</ul>;
}
