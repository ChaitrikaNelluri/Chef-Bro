import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useRef, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  Text,
  TextInput,
  View,
} from "react-native";

import { api } from "../../src/api";
import { colors, radius, spacing, type } from "../../src/theme";
import { Badge, Button, ErrorNote } from "../../src/ui";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  tools: string[];
  citations: string[];
}

let counter = 0;
const nextId = () => `m${++counter}`;

const STARTERS = [
  "What can I cook with eggs, tomatoes and rice?",
  "How do I fix a curry that's too salty?",
  "How should I store leftover dal?",
];

export default function ChatScreen() {
  const queryClient = useQueryClient();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const busyRef = useRef(false);
  const listRef = useRef<FlatList<Message>>(null);

  const send = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || busyRef.current) return;
      busyRef.current = true;
      setStreaming(true);
      setError(null);
      setInput("");

      const assistantId = nextId();
      setMessages((current) => [
        ...current,
        { id: nextId(), role: "user", content: text, tools: [], citations: [] },
        { id: assistantId, role: "assistant", content: "", tools: [], citations: [] },
      ]);

      const patch = (updater: (message: Message) => Message) =>
        setMessages((current) => current.map((m) => (m.id === assistantId ? updater(m) : m)));

      let active = conversationId;
      try {
        for await (const event of api.streamChat({
          message: text,
          conversation_id: active ?? undefined,
        })) {
          if (event.event === "start") {
            active = String(event.data.conversation_id);
            setConversationId(active);
          } else if (event.event === "token") {
            patch((m) => ({ ...m, content: m.content + String(event.data.text ?? "") }));
          } else if (event.event === "tool") {
            const name = String(event.data.name);
            patch((m) => ({ ...m, tools: [...m.tools, name] }));
          } else if (event.event === "citations") {
            const citations = (event.data.citations ?? []) as { document: string; section: string }[];
            patch((m) => ({ ...m, citations: citations.map((c) => `${c.document}${c.section ? ` · ${c.section}` : ""}`) }));
          } else if (event.event === "done") {
            patch((m) => ({ ...m, content: String(event.data.text ?? m.content) }));
          } else if (event.event === "error") {
            setError({ message: String(event.data.message), code: String(event.data.code ?? "") });
          }
        }
      } catch (err) {
        setError({
          message:
            err instanceof Error
              ? err.message
              : "Chef Bro could not answer. Check the API and its AI configuration.",
          code: err instanceof Error && "code" in err ? String((err as { code?: string }).code) : undefined,
        });
      } finally {
        busyRef.current = false;
        setStreaming(false);
        void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      }
    },
    [conversationId, queryClient],
  );

  return (
    <KeyboardAvoidingView
      style={{ flex: 1, backgroundColor: colors.ivory }}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
      keyboardVerticalOffset={88}
    >
      <FlatList
        ref={listRef}
        data={messages}
        keyExtractor={(item) => item.id}
        contentContainerStyle={{ padding: spacing.lg, gap: spacing.md }}
        onContentSizeChange={() => listRef.current?.scrollToEnd({ animated: true })}
        ListEmptyComponent={
          <View style={{ gap: spacing.md }}>
            <Text style={[type.title]}>What&apos;s in the kitchen, bro?</Text>
            <Text style={type.small}>
              Ask about a technique, a substitution, or what to make with what&apos;s left.
            </Text>
            {STARTERS.map((prompt) => (
              <Pressable
                key={prompt}
                onPress={() => void send(prompt)}
                accessibilityRole="button"
                style={{
                  backgroundColor: colors.white,
                  borderRadius: radius.md,
                  borderWidth: 1,
                  borderColor: colors.line,
                  padding: spacing.md,
                }}
              >
                <Text style={{ color: colors.forest, fontSize: 14 }}>{prompt}</Text>
              </Pressable>
            ))}
          </View>
        }
        renderItem={({ item }) => (
          <View
            style={{
              alignSelf: item.role === "user" ? "flex-end" : "flex-start",
              maxWidth: "88%",
              backgroundColor: item.role === "user" ? colors.forest : colors.white,
              borderWidth: item.role === "user" ? 0 : 1,
              borderColor: colors.line,
              borderRadius: radius.lg,
              padding: spacing.md,
              gap: 6,
            }}
          >
            {item.content ? (
              <Text
                style={{
                  color: item.role === "user" ? colors.cream : colors.ink,
                  fontSize: 15,
                  lineHeight: 22,
                }}
              >
                {item.content}
              </Text>
            ) : (
              <ActivityIndicator size="small" color={colors.forest} />
            )}
            {item.tools.length > 0 ? (
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 4 }}>
                {item.tools.map((tool, index) => (
                  <Badge key={`${tool}-${index}`} label={tool.replace(/_/g, " ")} />
                ))}
              </View>
            ) : null}
            {item.citations.length > 0 ? (
              <View style={{ borderTopWidth: 1, borderTopColor: colors.line, paddingTop: 6, gap: 2 }}>
                <Text style={[type.tiny, { fontSize: 10 }]}>Sources</Text>
                {item.citations.map((citation) => (
                  <Text key={citation} style={{ fontSize: 11, color: colors.muted }}>
                    {citation}
                  </Text>
                ))}
              </View>
            ) : null}
          </View>
        )}
      />

      <View
        style={{
          borderTopWidth: 1,
          borderTopColor: colors.line,
          backgroundColor: colors.white,
          padding: spacing.md,
          gap: spacing.sm,
        }}
      >
        {error ? (
          <View style={{ gap: 4 }}>
            <ErrorNote message={error.message} />
            {error.code === "ai_not_configured" ? (
              <Text style={{ fontSize: 11, color: colors.muted }}>
                Set AI_PROVIDER and its API key on the backend, then restart it. Chef Bro never
                fabricates a reply when the model is unavailable.
              </Text>
            ) : null}
          </View>
        ) : null}
        <View style={{ flexDirection: "row", gap: spacing.sm, alignItems: "center" }}>
          <TextInput
            value={input}
            onChangeText={setInput}
            placeholder="Ask Chef Bro…"
            placeholderTextColor={colors.muted}
            multiline
            style={{
              flex: 1,
              maxHeight: 120,
              minHeight: 44,
              borderRadius: radius.md,
              borderWidth: 1,
              borderColor: colors.line,
              paddingHorizontal: spacing.md,
              paddingVertical: 10,
              fontSize: 15,
              color: colors.ink,
            }}
            accessibilityLabel="Message Chef Bro"
          />
          <Button
            label={streaming ? "…" : "Send"}
            onPress={() => void send(input)}
            disabled={!input.trim()}
            loading={streaming}
          />
        </View>
      </View>
    </KeyboardAvoidingView>
  );
}
