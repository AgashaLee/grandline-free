"""Original, hand-written guide articles for the free site (/guides).

Pure data — no imports, no site helpers. dashboard.py renders each entry with
`_seo_shell` (see render_guide / render_guides_index). This is genuine original
content (not scraped) written to give the card database real editorial depth:
beginner explainers, how-to-read-a-card, deck-building and meta primers, each
cross-linked to the site's tools. Add a new article by appending a dict here;
the index page, routes and sitemap pick it up automatically.

Each entry:
  slug  -> URL is /guides/<slug>
  title -> <title>/OG title (keep under ~60 chars + " | Grand Line" is added)
  h1    -> on-page heading
  desc  -> meta description (~150 chars)
  lead  -> one-sentence standfirst under the H1
  body  -> article HTML (<h2>/<p>/<ul>/<a> only; no inline styles needed)
  updated -> ISO date shown as "Last updated"
"""

GUIDES = [
    {
        "slug": "beginners-guide",
        "title": "One Piece Card Game: A Beginner's Guide",
        "h1": "One Piece Card Game: A Beginner's Guide",
        "desc": "New to the One Piece Card Game? Learn what you need to play, the six "
                "colours, the card types, how you win and how a turn works — in plain English.",
        "lead": "Everything a brand-new player needs to understand the game, start to finish.",
        "updated": "2026-12-08",
        "body": """
<p>The One Piece Card Game (often shortened to <strong>OPTCG</strong>) is a two-player
trading card game by Bandai, based on Eiichiro Oda's <em>One Piece</em> manga and anime.
Two captains face off, each leading a crew of characters, and the first to break through
the other's defences wins. It is fast, colourful and surprisingly deep — but the core is
easy to pick up. This guide walks you through the essentials.</p>

<h2>What you need to play</h2>
<p>Each player brings three things to a game:</p>
<ul>
<li><strong>A Leader card</strong> — your captain. It sits face-up for the whole game,
sets which colours your deck can use, has its own power, and usually has a special ability.</li>
<li><strong>A 50-card deck</strong> — made of Character, Event and Stage cards (never
Leaders). This is the crew and tricks you draw from during the game.</li>
<li><strong>A DON!! deck</strong> — ten identical DON!! cards. These are your energy: you
add them each turn and spend them to play cards and power up attacks.</li>
</ul>

<h2>The six colours</h2>
<p>Every card belongs to one or more of six colours: <strong>Red, Green, Blue, Purple,
Black and Yellow</strong>. Your Leader decides which colours you are allowed to play — a
single-colour Leader can only use cards of that colour, while a two-colour Leader opens up
both. Each colour has its own personality: Red is aggressive, Green taps and rests cards,
Blue bounces cards back to hand, Purple spends DON!! for big plays, Black removes and lowers
cost, and Yellow manipulates the top of the deck and your Life.</p>

<h2>The card types</h2>
<ul>
<li><strong>Leader</strong> — your captain (one per deck), with a colour, power and Life value.</li>
<li><strong>Character</strong> — crew members you play to the field; they attack and block.</li>
<li><strong>Event</strong> — one-off effects (think spells or tricks) that resolve and go to the trash.</li>
<li><strong>Stage</strong> — locations that stay in play and provide an ongoing effect.</li>
</ul>
<p>You can browse every one of these in the free <a href="/database">Card Database</a>.</p>

<h2>How you win</h2>
<p>Your <strong>Life</strong> is a stack of cards set aside at the start of the game — the
number is printed on your Leader. When an attack gets through, you normally lose one Life
card (it goes into your hand, sometimes with a bonus <em>Trigger</em> effect). Once your
Life is gone, the <strong>next</strong> successful attack on you ends the game. So the goal
is simple: chip away your opponent's Life, then land the finishing hit — while stopping them
doing the same to you.</p>

<h2>A turn at a glance</h2>
<p>On your turn you:</p>
<ul>
<li><strong>Refresh</strong> your rested cards (stand them back up),</li>
<li><strong>Draw</strong> a card,</li>
<li><strong>Add DON!!</strong> from your DON!! deck (your energy grows each turn),</li>
<li><strong>Main phase</strong> — play Characters/Events/Stages and declare attacks with your
Characters and Leader,</li>
<li><strong>End</strong> your turn and pass to your opponent.</li>
</ul>
<p>During your opponent's attacks you can defend using <strong>Counter</strong> cards and
counter values from your hand to boost the power of whoever is being attacked.</p>

<h2>Where to go next</h2>
<p>Ready to try it? Learn <a href="/guides/how-to-read-a-card">how to read a card</a>, then
pick a Leader and build your first 50 in the free <a href="/deck-builder">Deck Builder</a>.
When you want to see what strong players are running, head to the
<a href="/meta">Meta Decks</a> page. The official
<a href="https://en.onepiece-cardgame.com/rules/" target="_blank" rel="noopener">rulebook</a>
is always the final word on specific rules.</p>
""",
    },
    {
        "slug": "how-to-read-a-card",
        "title": "How to Read a One Piece Card",
        "h1": "How to Read a One Piece Card",
        "desc": "Cost, power, counter, colour, type and keywords explained — learn to read "
                "any One Piece Card Game card at a glance.",
        "lead": "A quick tour of every number and symbol on a card, and the keywords you'll meet most.",
        "updated": "2026-12-08",
        "body": """
<p>Once you know where to look, every One Piece card tells you exactly what it does. Here is
what each part means — the same details you'll see on every card page in our
<a href="/database">Card Database</a>.</p>

<h2>The numbers</h2>
<ul>
<li><strong>Cost</strong> (top-left) — how much DON!! you must spend to play the card.
Leaders show a <strong>Life</strong> value here instead.</li>
<li><strong>Power</strong> — how hard the card hits and how well it defends. An attack wins
if the attacker's power is equal to or higher than the defender's.</li>
<li><strong>Counter</strong> — the red number (if any). During your opponent's turn you can
discard the card from hand to add that much power to whoever is defending.</li>
</ul>

<h2>Colour, type and attribute</h2>
<p>The <strong>colour</strong> band tells you which decks can run the card. The
<strong>type</strong> (Character, Event or Stage) tells you how it's played. The
<strong>attribute</strong> — Slash, Strike, Ranged, Special or Wisdom — matters for effects
that care about it. Cards also list <strong>traits</strong> (such as "Straw Hat Crew" or
"Navy") that many effects reference.</p>

<h2>The effect text</h2>
<p>The text box is where the card's real personality lives. Effects usually start with a
timing word that tells you <em>when</em> they happen — for example <strong>[On Play]</strong>
(when the card enters play), <strong>[When Attacking]</strong>, <strong>[Activate: Main]</strong>
(you choose to use it on your turn), or <strong>[On K.O.]</strong>.</p>

<h2>Keywords worth knowing</h2>
<ul>
<li><strong>Rush</strong> — can attack the turn it's played (normally characters can't).</li>
<li><strong>Blocker</strong> — can step in to be attacked instead of your Leader or another character.</li>
<li><strong>Double Attack</strong> — deals two Life damage instead of one when it hits.</li>
<li><strong>Banish</strong> — a Life card it deals goes straight to the trash instead of into hand (no Trigger).</li>
<li><strong>Trigger</strong> — a bonus effect that can fire when the card is flipped from your Life.</li>
</ul>

<h2>Put it into practice</h2>
<p>Open any card in the <a href="/database">Card Database</a> to see all of this laid out,
then read <a href="/guides/deck-building-basics">Deck-Building Basics</a> to learn how these
pieces fit together into a 50-card deck.</p>
""",
    },
    {
        "slug": "deck-building-basics",
        "title": "Deck-Building Basics",
        "h1": "Deck-Building Basics for the One Piece Card Game",
        "desc": "The 50-card rule, colour matching, the 4-copy limit and building a good cost "
                "curve — how to build your first competitive One Piece deck.",
        "lead": "The rules every deck must follow, plus the habits that make a deck actually work.",
        "updated": "2026-12-08",
        "body": """
<p>A One Piece deck is more than 50 good cards — it's 50 cards that work <em>together</em>
behind one Leader. Here are the rules you must follow and the ideas that turn a pile of cards
into a real deck. You can apply all of it instantly in the free
<a href="/deck-builder">Deck Builder</a>.</p>

<h2>The hard rules</h2>
<ul>
<li>Your deck is <strong>exactly 50 cards</strong>, not counting your Leader.</li>
<li>Every card's colour must be <strong>within your Leader's colours</strong>. A two-colour
card needs a Leader that has both of those colours.</li>
<li>You may include at most <strong>four copies</strong> of any card with the same card number.</li>
<li>No Leader cards go in the 50 — your Leader is separate.</li>
</ul>

<h2>Start with the Leader</h2>
<p>The Leader is the single most important choice: it sets your colours, your Life total and
a game plan. Aggressive Leaders want cheap, hard-hitting characters; control Leaders want
removal and defensive cards. Pick the Leader first, then build the 50 to support what it
wants to do.</p>

<h2>Build a cost curve</h2>
<p>If every card costs 7, you'll do nothing for the first several turns. A healthy deck has a
<strong>curve</strong> — plenty of cheap cards (cost 1–3) to act early, a solid core in the
middle (4–5), and a smaller number of expensive finishers (6+). As a rough starting point,
lean on the early and middle costs and keep your top end tight.</p>

<h2>Balance your card types</h2>
<p>Most decks are mainly <strong>Characters</strong> — they're how you attack and defend. A
handful of <strong>Events</strong> add removal, draw or combat tricks, and many good Events
also carry a <strong>Counter</strong> value so they defend you earlier in the game. A
<strong>Stage</strong> or two can add a useful ongoing effect. Don't forget defence: cards
with counter values are what keep your Life intact.</p>

<h2>Refine with the meta</h2>
<p>Once your deck runs, compare it with what's winning on the <a href="/meta">Meta Decks</a>
page and swap cards that underperform. Deck-building is iterative — small, tested changes beat
big guesses. New sets can shake everything up, so keep an eye on
<a href="/spoilers">New &amp; Upcoming Cards</a> too.</p>
""",
    },
    {
        "slug": "understanding-the-meta",
        "title": "Understanding the Meta",
        "h1": "Understanding the One Piece Card Game Meta",
        "desc": "What 'the meta' means, why it shifts, and how to use tournament results to "
                "pick a deck and prepare for your next event.",
        "lead": "How to read the competitive landscape — and use it to pick your next deck.",
        "updated": "2026-12-08",
        "body": """
<p>You'll hear players talk about "the meta" constantly. It simply means the
<strong>most successful and most popular decks right now</strong> — the decks you should
expect to face and plan against. Understanding it is the fastest way to improve. Our
<a href="/meta">Meta Decks</a> page pulls this straight from recent tournament results.</p>

<h2>Why the meta changes</h2>
<p>The meta is never fixed. It shifts whenever a <strong>new set</strong> adds powerful cards,
when Bandai issues a <strong>ban or restriction</strong>, or simply as players solve the
format and find better builds. That's why a deck that dominated three months ago may be
mid-tier today — and why it pays to check current data rather than old guides.</p>

<h2>Archetypes and Leaders</h2>
<p>Decks are usually named after their Leader — for example a "Red Luffy" or "Purple
Kaido" deck. Each Leader creates an <strong>archetype</strong> with a recognisable game plan:
rush aggression, big-DON!! ramp, control-and-remove, and so on. Learning the handful of top
archetypes means you'll know roughly what your opponent is trying to do the moment you see
their Leader.</p>

<h2>Reading tournament results</h2>
<p>When you look at results, weigh <strong>how many copies placed</strong> and
<strong>how high</strong>, not just a single win. A deck that puts several players into the
top cut of a large event is a safer bet than one that spiked a single small tournament. Our
Meta page lets you filter by region and set-format so you compare like with like.</p>

<h2>Using the meta without copying it</h2>
<p>You don't have to "net-deck" the number-one list. Many players pick a deck they enjoy,
then use the meta to <strong>tune their defences</strong> against the decks they'll actually
meet. Either way, start from current data: open the <a href="/meta">Meta Decks</a> page, see
what's winning, and build or adjust in the <a href="/deck-builder">Deck Builder</a>.</p>
""",
    },
]
