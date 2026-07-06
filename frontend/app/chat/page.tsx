import ChatWindow from "./components/ChatWindow";

export default function ChatPage() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">Chat with the reservation assistant</h1>
        <p className="text-sm text-neutral-500 dark:text-neutral-400">
          Search hotels, ask policy questions, or book a room — routed across specialist agents.
        </p>
      </div>
      <ChatWindow />
    </div>
  );
}
