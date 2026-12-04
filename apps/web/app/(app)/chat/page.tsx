"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BookMarked,
  MessageSquarePlus,
  Plus,
  SendHorizontal,
  Sparkles,
  Trash2,
  Wrench,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { ChefBroMascot } from "@/components/brand";
import { PageHeader } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { Citation, ConversationSummary } from "@chefbro/shared-types";

interface LocalMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  toolCalls: { name: string; status: string }[];
  streaming?: boolean;
}

let localId = 0;
const nextId = () => `local-${++localId}`;

const TOOL_LABELS: Record<string, string> = {
  search_recipes: "Searched recipes",
  get_user_preferences: "Read your preferences",
  get_pantry_inventory: "Checked your pantry",
  calculate_nutrition: "Calculated nutrition",
  generate_meal_plan: "Drafted a meal plan",
  create_grocery_list: "Built a grocery list",
  get_recipe_details: "Opened a recipe",
  get_cooking_instructions: "Pulled cooking steps",
  check_allergy_restrictions: "Checked allergies",
  schedule_meal_reminder: "Scheduled a reminder",
};

export default function ChatPage() {
  const queryClient = useQueryClient();
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<LocalMessage[]>([]);
  const [input, setInput] = useState("");
  const [usePantry, setUsePantry] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const [saveDraft, setSaveDraft] = useState<{ name: string; body: string } | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const streamingRef = useRef(false);

  const conversations = useQuery({
    queryKey: ["conversations"],
    queryFn: () => api.conversations(),
  });

  const starterSuggestions = useQuery({
    queryKey: ["chat-suggestions"],
    queryFn: () => api.chatSuggestions(),
  });

  const conversation = useQuery({
    queryKey: ["conversation", activeId],
    queryFn: () => api.conversation(activeId as string),
    enabled: Boolean(activeId),
  });

  useEffect(() => {
    if (!conversation.data || streamingRef.current) return;
    setMessages(
      conversation.data.messages
        .filter((message) => message.role !== "tool")
        .map((message) => ({
          id: message.id,
          role: message.role === "user" ? "user" : "assistant",
          content: message.content,
          citations: message.citations ?? [],
          toolCalls: message.tool_calls ?? [],
        })),
    );
  }, [conversation.data]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, streaming]);

  const deleteConversation = useMutation({
    mutationFn: (id: string) => api.deleteConversation(id),
    onSuccess: (_data, id) => {
      if (id === activeId) {
        setActiveId(null);
        setMessages([]);
      }
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
    },
  });

  const saveRecipe = useMutation({
    mutationFn: (payload: { name: string; description: string; ingredients: string[]; steps: string[] }) =>
      api.saveRecipeFromChat(activeId as string, {
        ...payload,
        cuisine: "global",
        servings: 2,
      }),
    onSuccess: () => {
      setSaveDraft(null);
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
    },
  });

  const send = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || streamingRef.current) return;

      streamingRef.current = true;
      setStreaming(true);
      setError(null);
      setInput("");
      setSuggestions([]);

      const userMessage: LocalMessage = {
        id: nextId(),
        role: "user",
        content: text,
        citations: [],
        toolCalls: [],
      };
      const assistantId = nextId();
      setMessages((current) => [
        ...current,
        userMessage,
        { id: assistantId, role: "assistant", content: "", citations: [], toolCalls: [], streaming: true },
      ]);

      const updateAssistant = (patch: (message: LocalMessage) => LocalMessage) =>
        setMessages((current) =>
          current.map((message) => (message.id === assistantId ? patch(message) : message)),
        );

      let conversationId = activeId;
      try {
        for await (const event of api.streamChat({
          message: text,
          conversation_id: conversationId ?? undefined,
          use_pantry: usePantry,
        })) {
          if (event.event === "start") {
            conversationId = String(event.data.conversation_id);
            setActiveId(conversationId);
          } else if (event.event === "token") {
            const chunk = String(event.data.text ?? "");
            updateAssistant((message) => ({ ...message, content: message.content + chunk }));
          } else if (event.event === "tool") {
            updateAssistant((message) => ({
              ...message,
              toolCalls: [
                ...message.toolCalls,
                { name: String(event.data.name), status: String(event.data.status) },
              ],
            }));
          } else if (event.event === "citations") {
            const citations = (event.data.citations ?? []) as Citation[];
            updateAssistant((message) => ({ ...message, citations }));
          } else if (event.event === "done") {
            updateAssistant((message) => ({
              ...message,
              content: String(event.data.text ?? message.content),
              toolCalls: (event.data.tool_calls as { name: string; status: string }[]) ?? message.toolCalls,
              citations: (event.data.citations as Citation[]) ?? message.citations,
              streaming: false,
            }));
            setSuggestions((event.data.suggested_followups as string[]) ?? []);
          } else if (event.event === "error") {
            setError({
              message: String(event.data.message ?? "Something went wrong."),
              code: event.data.code ? String(event.data.code) : undefined,
            });
          }
        }
      } catch (err) {
        const code = err instanceof Error && "code" in err ? String((err as { code?: string }).code) : undefined;
        setError({
          message: err instanceof Error ? err.message : "Chef Bro could not answer just now.",
          code,
        });
        updateAssistant((message) => ({
          ...message,
          content: message.content || "I couldn't finish that answer. Please try again.",
        }));
      } finally {
        streamingRef.current = false;
        setStreaming(false);
        updateAssistant((message) => ({ ...message, streaming: false }));
        void queryClient.invalidateQueries({ queryKey: ["conversations"] });
        if (conversationId) {
          void queryClient.invalidateQueries({ queryKey: ["conversation", conversationId] });
        }
      }
    },
    [activeId, queryClient, usePantry],
  );

  const list: ConversationSummary[] = conversations.data?.items ?? [];
  const starter = starterSuggestions.data?.suggestions ?? [];

  function startNew() {
    setActiveId(null);
    setMessages([]);
    setSuggestions([]);
    setError(null);
  }

  return (
    <div className="flex h-[calc(100dvh-7rem)] flex-col gap-4 lg:h-[calc(100dvh-5rem)]">
      <PageHeader
        eyebrow="AI chef"
        title="Cook it through with Chef Bro"
        description="Ask about techniques, substitutions, scaling or what to make from what's left in the fridge."
        actions={
          <Button variant="outline" onClick={startNew}>
            <MessageSquarePlus className="h-4 w-4" aria-hidden /> New chat
          </Button>
        }
      />

      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[16rem_1fr]">
        <aside className="hidden min-h-0 flex-col overflow-hidden rounded-2xl border border-line bg-white lg:flex">
          <div className="border-b border-line px-4 py-3">
            <p className="eyebrow">Conversations</p>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto p-2">
            {list.length === 0 ? (
              <p className="p-3 text-sm text-muted">No conversations yet. Ask something to start one.</p>
            ) : (
              <ul className="space-y-1">
                {list.map((item) => (
                  <li key={item.id} className="group relative">
                    <button
                      type="button"
                      onClick={() => setActiveId(item.id)}
                      className={cn(
                        "w-full rounded-xl px-3 py-2.5 text-left transition-colors",
                        activeId === item.id ? "bg-forest text-cream" : "hover:bg-forest/5",
                      )}
                    >
                      <span className="line-clamp-1 block text-sm font-medium">{item.title}</span>
                      <span
                        className={cn(
                          "line-clamp-1 block text-xs",
                          activeId === item.id ? "text-cream/70" : "text-muted",
                        )}
                      >
                        {item.preview || `${item.message_count} messages`}
                      </span>
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete conversation ${item.title}`}
                      onClick={() => deleteConversation.mutate(item.id)}
                      className={cn(
                        "absolute right-2 top-2 rounded-full p-1.5 opacity-0 transition-opacity group-hover:opacity-100 focus:opacity-100",
                        activeId === item.id ? "text-cream/80 hover:bg-cream/10" : "text-muted hover:bg-forest/5",
                      )}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>

        <section className="flex min-h-0 flex-col overflow-hidden rounded-2xl border border-line bg-white">
          <div className="flex items-center gap-3 border-b border-line bg-cream/50 px-4 py-2.5">
            <ChefBroMascot size={32} mood={streaming ? "thinking" : "happy"} />
            <div className="min-w-0">
              <p className="text-sm font-semibold text-forest-deep">Chef Bro</p>
              <p className="text-[0.7rem] text-muted">
                {streaming ? "Cooking up an answer…" : "Grounded in verified recipes and cooking notes"}
              </p>
            </div>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6">
            {messages.length === 0 ? (
              <div className="mx-auto flex max-w-lg flex-col items-center py-6 text-center">
                <ChefBroMascot size={72} />
                <h2 className="mt-4 text-xl">What&apos;s in the kitchen, bro?</h2>
                <p className="mt-1.5 text-sm text-muted">
                  Try “I have eggs, tomatoes and rice — what can I make?” or ask why a dish went
                  wrong.
                </p>
                <div className="mt-5 grid w-full gap-2">
                  {(starter.length > 0
                    ? starter
                    : [
                        "What can I cook with eggs, tomatoes and rice?",
                        "How do I fix a curry that's too salty?",
                        "How do I store leftover dal?",
                        "Explain tempering spices to a beginner",
                      ]
                  ).map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void send(prompt)}
                      className="rounded-xl border border-line bg-cream/40 px-3.5 py-2.5 text-left text-sm text-forest transition-colors hover:border-forest/30 hover:bg-cream"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <ol className="space-y-5">
                {messages.map((message) => (
                  <li
                    key={message.id}
                    className={cn("flex gap-3", message.role === "user" ? "justify-end" : "justify-start")}
                  >
                    {message.role === "assistant" ? (
                      <ChefBroMascot size={30} className="mt-1 hidden sm:block" />
                    ) : null}
                    <div className={cn("max-w-[88%] sm:max-w-[80%]", message.role === "user" && "text-right")}>
                      <div
                        className={cn(
                          "inline-block rounded-2xl px-4 py-3 text-left text-sm",
                          message.role === "user"
                            ? "rounded-br-sm bg-forest text-cream"
                            : "rounded-bl-sm bg-ivory text-ink",
                        )}
                      >
                        <p className="whitespace-pre-wrap leading-relaxed">
                          {message.content}
                          {message.streaming && !message.content ? "…" : null}
                        </p>
                        {message.streaming && message.content ? (
                          <span className="ml-0.5 inline-block h-3.5 w-1.5 animate-pulse bg-accent align-middle" />
                        ) : null}
                      </div>

                      {message.toolCalls.length > 0 ? (
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {message.toolCalls.map((tool, index) => (
                            <Badge key={`${tool.name}-${index}`} tone="outline">
                              <Wrench className="h-3 w-3" aria-hidden />
                              {TOOL_LABELS[tool.name] ?? tool.name}
                              {tool.status !== "ok" ? ` · ${tool.status}` : ""}
                            </Badge>
                          ))}
                        </div>
                      ) : null}

                      {message.citations.length > 0 ? (
                        <div className="mt-2 rounded-xl border border-line bg-white px-3 py-2 text-left">
                          <p className="text-[0.68rem] font-semibold uppercase tracking-wide text-muted">
                            Sources
                          </p>
                          <ul className="mt-1 space-y-0.5">
                            {message.citations.map((citation) => (
                              <li key={citation.chunk_id} className="text-xs text-muted">
                                <span className="font-medium text-forest">{citation.document}</span>
                                {citation.section ? ` · ${citation.section}` : ""}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : null}

                      {message.role === "assistant" && !message.streaming && message.content && activeId ? (
                        <div className="mt-1.5 flex gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              setSaveDraft({ name: firstLine(message.content), body: message.content })
                            }
                            className="inline-flex items-center gap-1 text-xs font-medium text-muted hover:text-forest"
                          >
                            <BookMarked className="h-3.5 w-3.5" aria-hidden /> Save as a recipe
                          </button>
                        </div>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ol>
            )}

            {error ? (
              <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-gold/70 bg-gold-soft/50 px-4 py-3 text-sm text-forest">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-accent-dark" aria-hidden />
                <div>
                  <p className="font-medium">{error.message}</p>
                  {error.code === "ai_not_configured" ? (
                    <p className="mt-1 text-xs text-forest/80">
                      Set <code className="rounded bg-white/70 px-1">AI_PROVIDER</code> and the matching
                      API key in the backend <code className="rounded bg-white/70 px-1">.env</code>, then
                      restart the API. Chef Bro never fakes a reply when the model is unavailable.
                    </p>
                  ) : null}
                </div>
              </div>
            ) : null}
            <div ref={bottomRef} />
          </div>

          <div className="border-t border-line bg-cream/40 px-3 py-3 sm:px-4">
            {suggestions.length > 0 ? (
              <div className="mb-2 flex flex-wrap gap-1.5">
                {suggestions.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => void send(suggestion)}
                    className="rounded-full border border-line bg-white px-3 py-1.5 text-xs text-forest hover:border-forest/30"
                  >
                    <Sparkles className="mr-1 inline h-3 w-3 text-accent" aria-hidden />
                    {suggestion}
                  </button>
                ))}
              </div>
            ) : null}

            <form
              onSubmit={(event) => {
                event.preventDefault();
                void send(input);
              }}
              className="flex items-end gap-2"
            >
              <label className="sr-only" htmlFor="chat-input">
                Message Chef Bro
              </label>
              <Textarea
                id="chat-input"
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void send(input);
                  }
                }}
                rows={1}
                placeholder="Ask Chef Bro anything about cooking…"
                className="min-h-11 flex-1 resize-none py-3"
                disabled={streaming}
              />
              <Button type="submit" size="icon" aria-label="Send message" loading={streaming} disabled={!input.trim()}>
                <SendHorizontal className="h-4 w-4" />
              </Button>
            </form>

            <div className="mt-2 flex items-center justify-between">
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-muted">
                <input
                  type="checkbox"
                  checked={usePantry}
                  onChange={(event) => setUsePantry(event.target.checked)}
                  className="h-3.5 w-3.5 rounded border-line accent-[#173B32]"
                />
                Use my pantry as context
              </label>
              <span className="text-[0.68rem] text-muted">Enter to send · Shift+Enter for a new line</span>
            </div>
          </div>
        </section>
      </div>

      <Dialog open={Boolean(saveDraft)} onOpenChange={(open) => !open && setSaveDraft(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Save this answer as a recipe</DialogTitle>
            <DialogDescription>
              Chef Bro only saves what you confirm. Check the ingredients and steps before saving.
            </DialogDescription>
          </DialogHeader>
          {saveDraft ? (
            <form
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                const form = new FormData(event.currentTarget);
                saveRecipe.mutate({
                  name: String(form.get("name") ?? ""),
                  description: String(form.get("description") ?? ""),
                  ingredients: String(form.get("ingredients") ?? "")
                    .split("\n")
                    .map((line) => line.trim())
                    .filter(Boolean),
                  steps: String(form.get("steps") ?? "")
                    .split("\n")
                    .map((line) => line.trim())
                    .filter(Boolean),
                });
              }}
            >
              <Field label="Recipe name" htmlFor="recipe-name">
                <Input id="recipe-name" name="name" defaultValue={saveDraft.name} required minLength={2} />
              </Field>
              <Field label="Description" htmlFor="recipe-description">
                <Textarea id="recipe-description" name="description" defaultValue={saveDraft.body.slice(0, 500)} />
              </Field>
              <Field
                label="Ingredients — one per line"
                htmlFor="recipe-ingredients"
                hint="Include quantities, e.g. “2 eggs” or “150 g rice”."
              >
                <Textarea id="recipe-ingredients" name="ingredients" rows={4} required placeholder={"2 eggs\n150 g cooked rice\n1 tomato"} />
              </Field>
              <Field label="Steps — one per line" htmlFor="recipe-steps">
                <Textarea id="recipe-steps" name="steps" rows={4} required placeholder={"Heat the pan\nScramble the eggs"} />
              </Field>
              <Button type="submit" className="w-full" loading={saveRecipe.isPending}>
                <Plus className="h-4 w-4" aria-hidden /> Save recipe
              </Button>
            </form>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function firstLine(text: string): string {
  const line = text.split("\n").find((entry) => entry.trim().length > 0) ?? "Chef Bro recipe";
  return line.replace(/^#+\s*/, "").replace(/[*_`]/g, "").slice(0, 120);
}

