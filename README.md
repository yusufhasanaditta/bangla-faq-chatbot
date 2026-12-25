# Bangla FAQ Chatbot

An offline chatbot that answers a shop's common questions in Bangla, Banglish or English. It needs only Python: no API key, no model download, no internet.

![Chat page answering Bangla and Banglish questions](docs/screenshot.png)

**Live demo:** https://bangla-faq-chatbot-yusuf.vercel.app

## The problem

Small online shops in Bangladesh answer the same questions all day: delivery charge, bKash, returns. Customers type them as "ডেলিভারি চার্জ কত?", "delivery charge koto" or "delibhari charge", and a simple keyword bot misses most of these.

## Run it

Needs Python 3.10 or newer.

```bash
python app.py          # web page at http://127.0.0.1:8001
python app.py --cli    # chat in the terminal
```

## Use it for your own shop

Edit `data/faq.json`. Each entry has example questions, one answer and optional keywords. The included shop, prices and coupon are made up.

## How it works

1. **Clean the text.** Unicode is normalised so that same-looking Bangla compares equal, and ০-৯ become 0-9.
2. **Match Bangla with Banglish.** Every word also gets a consonant "sound key". ডেলিভারি, `delivery` and `delibhari` all become `dlbr`.
3. **Compare.** TF-IDF over words, letter groups and sound keys finds the closest example question. A keyword adds a small bonus, but is never enough alone.
4. **Admit not knowing.** Below a set confidence, the bot says so and offers the three closest questions.

The bot retrieves written answers. It does not generate text, so it cannot invent a price or a policy.

## Results

`python evaluate.py` on 32 questions written after the last engine change and not used for tuning:

| Questions | Correct |
|---|---|
| About the shop | 21 of 24 |
| Unrelated, should be refused | 8 of 8 |

In all three misses the bot said it did not know. The set is small and was written by the project's author, so expect lower numbers with real customers. An earlier version answered "fruit ache?" with the return policy, because "fruit" sounds like ফেরত; that case is now a test.

## Limits

- It treats each message separately and does not remember the conversation.
- New wording for a topic may need another example question in `faq.json`.

## Deploy

`vercel deploy --prod` publishes `web/` and runs `api/ask.py` as a Python function. On the live demo, questions are sent to that function; the app does not store or log them. After changing the page text, run `python build_text.py web` to refresh `index.md` and `llms.txt`.

## Tests

```bash
python -m unittest
```

MIT License.
