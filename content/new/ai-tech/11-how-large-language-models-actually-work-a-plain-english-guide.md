---
title: "How Large Language Models Actually Work: A Plain-English Guide"
slug: how-large-language-models-actually-work-a-plain-english-guide
category: AI & Tech
date: 2026-11-30T06:00:00
excerpt: ChatGPT, Claude, Gemini and friends explained without maths: tokens, training, prediction, context windows, and why they sometimes get things wrong.
tags: AI, large language models, ChatGPT, how AI works, beginners
---

Every week someone asks me a version of the same question: "How does ChatGPT actually know things?" Some people imagine a giant database of answers. Others imagine a digital brain that thinks like a person. Neither picture is right, and both lead to mistakes in how we use these tools.

I use AI tools every day to plan videos, write scripts and organise BruziVerse, so I wanted a clear mental model of what is going on inside. This guide is that model, in plain English. No equations, no jargon you can't follow. By the end you'll understand why AI chatbots are brilliant at some things, oddly bad at others, and how to get better results from them.

## The one-sentence version

A large language model (LLM) is a program that has learned, from an enormous amount of text, to predict what piece of text should come next. Everything else, the essays, the code, the jokes, the recipes, comes from doing that one thing extremely well, again and again.

That sounds too simple to explain what these tools can do. The magic is in the scale and in what the model had to learn in order to predict well.

## Step 1: Turning words into tokens

Computers work with numbers, not words. So the first job is to chop text into small pieces called **tokens** and give each piece a number.

A token is often a whole common word ("the", "food", "Chennai"), but longer or rarer words get split into parts. "Unbelievable" might become "un", "believ", "able". Tamil, Hindi and other languages written in their own scripts are often split into more, smaller tokens than English, which is one reason models have historically been a little weaker or more expensive in Indian languages, though this is improving quickly.

Why does this matter to you?

- **Limits are counted in tokens, not words.** When a tool says it can handle a certain amount of text, that's tokens. Roughly, a token is about three-quarters of an English word.
- **Spelling and counting tasks can be oddly hard.** The model sees chunks, not individual letters, which is why it can stumble on "how many r's are in strawberry" type questions.

## Step 2: Learning from a mountain of text

Before a model can chat with you, it goes through **pre-training**. It reads a huge collection of text: books, websites, articles, code and more. The training process is simple to describe:

1. Show the model some text with the next token hidden.
2. Ask it to guess the hidden token.
3. Compare the guess with the real answer.
4. Nudge the model's internal settings slightly so the right answer becomes a bit more likely next time.
5. Repeat this billions and billions of times.

Those internal settings are called **parameters**. Modern models have billions of them. You can think of parameters as a vast number of tiny dials. No single dial stores "the capital of France is Paris". Instead, knowledge and skills are spread across patterns in all those dials together.

### Why prediction leads to "understanding"

Here's the clever part. To predict the next word in a chemistry textbook well, it helps to have learned some chemistry. To predict the next line of Python code, it helps to have learned how Python works. To predict the end of a mystery novel, it helps to keep track of characters and clues.

So while the goal is just "predict the next token", the model ends up absorbing grammar, facts, reasoning patterns, styles of writing and even some common sense. Researchers still debate how deep this "understanding" goes, but the practical result is a tool that can explain, summarise, translate and write in a way that feels intelligent.

## Step 3: Turning a text predictor into an assistant

A model that has only been pre-trained is like a very well-read autocomplete. If you type a question, it might continue with more questions, because that's what text on the internet often looks like.

To make it a helpful assistant, companies do further training:

- **Instruction tuning:** The model is trained on examples of good responses to instructions, so it learns to answer rather than ramble.
- **Feedback training:** People (and sometimes other AI systems) compare different responses and rate which is more helpful, honest and harmless. The model is then adjusted to produce more responses like the preferred ones.
- **Safety training:** The model learns to decline clearly harmful requests and to be careful with sensitive topics.

This is why different chatbots have different "personalities" and different strengths even when they are built on similar ideas.

## Step 4: What happens when you type a message

When you send a message, roughly this happens:

1. Your message, plus the conversation so far and any hidden instructions from the app, is turned into tokens.
2. The model processes all those tokens at once and calculates, for every possible next token, how likely it is.
3. One token is picked, usually one of the most likely ones, with a bit of controlled randomness.
4. That token is added to the text, and the whole process repeats for the next token.
5. This continues until the model produces an "end" signal.

That's why answers appear word by word on screen. The model is literally writing one small piece at a time.

### The attention trick

The breakthrough behind modern LLMs is a design called the **transformer**, which uses a mechanism called **attention**. In simple terms, attention lets the model decide, for each word it's processing, which other words in the text are most relevant.

In the sentence "Priya gave the book to Arun because he asked for it", attention helps the model connect "he" to "Arun". In a long document, it helps connect a question at the end to a detail on page one. This ability to weigh relationships across long stretches of text is a big reason these models are so capable.

## The context window: the model's working memory

Every model has a **context window**: the maximum amount of text (in tokens) it can consider at once. Everything inside the window, your messages, its replies, any documents you pasted, is available to it. Anything outside is simply not seen.

Practical consequences:

- In a very long chat, early details may fall out of the window or get less attention. Restating key facts helps.
- Pasting a long PDF uses up a lot of the window.
- The model doesn't "remember" you between separate chats unless the app has a specific memory feature that stores notes and feeds them back in.

## Why LLMs make things up

This is the most important thing to understand. An LLM is built to produce **plausible** text, not to look up verified facts. Most of the time, plausible and true overlap, especially for common knowledge. But when the model doesn't really "know" something, it may still produce a confident-sounding answer. This is called **hallucination**.

It happens more with:

- Specific numbers, dates and statistics
- Quotes and citations (it may invent a realistic-looking source)
- Niche topics with little training data
- Very recent events after its training cutoff
- Local details, such as a small shop's opening hours

Many assistants now connect to web search or your documents, which reduces this problem, but doesn't remove it. The habit to build: **treat AI output as a smart first draft, not a final authority.** Check anything important.

## What LLMs are genuinely good at

- **Explaining concepts** at whatever level you need ("explain like I'm 12")
- **Drafting and rewriting**: emails, essays, captions, scripts
- **Summarising** long text you provide
- **Brainstorming** ideas, names, angles
- **Translating** and adjusting tone
- **Coding help**, especially for common tasks
- **Structuring messy thoughts** into plans, tables and checklists

## What they're weaker at

- Guaranteed factual accuracy without sources
- Precise arithmetic on long calculations (unless the tool runs real code)
- Knowing anything about you that you haven't told them
- Very recent news, unless search is connected
- Judgement calls that need real-world context, like medical diagnosis or legal decisions

## How to get better answers (now that you know how it works)

Because the model predicts based on the text it sees, **you shape the output by shaping the input.**

1. **Give context.** "I'm a Class 10 student in Tamil Nadu preparing for board exams" leads to far better help than "explain photosynthesis".
2. **Say what you want the output to look like.** Length, format, tone, audience.
3. **Provide examples.** Paste a sample of the style you like.
4. **Paste the source material.** If you want a summary of a document, give it the document instead of asking it to recall.
5. **Ask it to show uncertainty.** "If you're not sure, say so" genuinely helps.
6. **Iterate.** Treat it as a conversation. "Shorter", "more casual", "add an example from Chennai".

## A note on privacy

When you type into a cloud AI service, your text goes to that company's servers. Depending on the service and your settings, it may be stored or used to improve models. Before pasting personal information, client data or anything confidential, check the privacy settings and your workplace rules. For sensitive work, some people use business plans with stronger privacy terms, or models that run locally on their own computer.

## Frequently asked questions

### Does the AI understand what it's saying?
It depends on what you mean by "understand". It has learned rich patterns that let it reason through many problems, but it doesn't have experiences, feelings or a body in the world. It's best treated as a very capable tool, not a person.

### Is it searching the internet when it answers?
Only if the app has a search or browsing feature turned on. Otherwise it's answering from patterns learned during training, which is why it may not know recent events.

### Why do I get different answers to the same question?
A little randomness is built into how the next token is chosen, so responses vary. The underlying model, settings and conversation history also affect the output.

### Will LLMs keep getting better?
They have improved rapidly, through bigger and better-trained models, better data, and tools like search and code execution. But the core habit of checking important facts will stay useful.

## The takeaway

Large language models are prediction machines trained on huge amounts of text. They chop words into tokens, use attention to connect ideas, and generate answers one piece at a time. That design makes them superb at explaining, drafting and organising, and prone to confidently making things up when they're unsure. **Give them context, paste your sources, ask for the format you need, and verify anything that matters.** Use them that way, and they become one of the most useful tools you've ever had.
