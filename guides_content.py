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
    {
        "slug": "red-deck-guide",
        "title": "Red Decks Explained",
        "h1": "Red Decks Explained: Aggression in the One Piece Card Game",
        "desc": "What Red does best in the One Piece Card Game: fast starts, wide boards and "
                "power pumps. Learn the Red game plan, its strengths, weaknesses and key Leaders.",
        "lead": "The colour of aggression — how Red wins by hitting first, hitting wide and hitting hard.",
        "updated": "2026-12-22",
        "body": """
<p>Red is the beginner-friendly colour and the home of pure aggression. If you like ending
games quickly and keeping the pressure on, Red is where you start. Here is what the colour
does, where it shines and where it struggles. You can browse every Red card in the free
<a href="/database">Card Database</a>.</p>

<h2>What Red wants to do</h2>
<p>Red's plan is simple and brutal: <strong>get characters onto the field early and attack
before your opponent is ready</strong>. Red leans on cheap, hard-hitting characters, effects
that raise power for a turn, and the ability to attack from several angles at once. The idea
is to race your opponent's <a href="/guides/life-and-triggers">Life</a> down and land a
finishing hit before they stabilise.</p>

<h2>Signature tools</h2>
<ul>
<li><strong>Cheap characters</strong> that fill the board on turns 1–3.</li>
<li><strong>Power pumps</strong> — effects that give a character +1000 (or more) power for
the turn so attacks punch above their cost.</li>
<li><strong>Rush</strong> characters that can attack the turn they're played.</li>
<li><strong>"Swing wide"</strong> boards — several attackers forcing your opponent to use up
blockers and counters faster than they'd like.</li>
</ul>

<h2>Strengths and weaknesses</h2>
<p><strong>Strengths:</strong> fast, proactive and punishing. Red dictates the pace and
punishes slow or greedy starts. It's also one of the easiest colours to learn.</p>
<p><strong>Weaknesses:</strong> Red can <em>run out of gas</em> — if the early rush is
blunted by big blockers, removal or a strong defensive wall, an empty hand becomes a real
problem. Control decks that survive the first few turns often turn the corner against Red.</p>

<h2>Iconic Leaders and archetypes</h2>
<p>Red is famous for its Straw Hat aggression — rush-style <strong>Luffy</strong> and
<strong>Zoro</strong> decks that flood the board, as well as high-power "swing for the fences"
Leaders like <strong>Shanks</strong> and <strong>Kid</strong>, and big-body Red builds around
<strong>Whitebeard (Newgate)</strong>. The exact best lists shift with each set, so always
check the current <a href="/meta">Meta Decks</a> page.</p>

<h2>Is Red for you?</h2>
<p>If you want short, decisive games and a clear plan, try a Red Leader first. Pick one in the
<a href="/deck-builder">Deck Builder</a>, fill the early curve with cheap attackers, and add a
few power pumps. Then read <a href="/guides/deck-building-basics">Deck-Building Basics</a> to
tighten the list.</p>
""",
    },
    {
        "slug": "green-deck-guide",
        "title": "Green Decks Explained",
        "h1": "Green Decks Explained: Tempo and Resting in the One Piece Card Game",
        "desc": "Green's game is tempo: resting your opponent's characters so they can't attack "
                "or block. Learn the Green plan, strengths, weaknesses and key Leaders.",
        "lead": "The colour of control-through-tempo — win by deciding which of your opponent's cards get to act.",
        "updated": "2026-12-22",
        "body": """
<p>Green is the tempo colour. Instead of destroying your opponent's board, Green
<strong>rests</strong> it — turning characters sideways so they can't attack or block — and
builds a steady advantage from there. It rewards patient, thoughtful play. Browse Green cards
in the <a href="/database">Card Database</a>.</p>

<h2>What Green wants to do</h2>
<p>Green aims to <strong>control the tempo of the game</strong>: keep its own board standing,
keep the opponent's board rested and useless, and grind out a lead over several turns. Many
Green decks also draw extra cards and ramp by resting DON!! early, letting them play ahead of
schedule.</p>

<h2>Signature tools</h2>
<ul>
<li><strong>Rest effects</strong> — tap down an opponent's character so it can't block your
attacks or swing back.</li>
<li><strong>Sturdy characters</strong> with high power that are hard to trade with.</li>
<li><strong>Card draw</strong> to keep your hand full for a long game.</li>
<li><strong>DON!! ramp</strong> — resting DON!! or characters to accelerate into bigger plays.</li>
</ul>

<h2>Strengths and weaknesses</h2>
<p><strong>Strengths:</strong> excellent board control and a strong mid-to-late game. Green
can neutralise an opponent's best attacker without spending a card to remove it.</p>
<p><strong>Weaknesses:</strong> resting isn't removal — a rested character stands back up next
turn, so pure Green can struggle to <em>close out</em> games and can be out-raced by the
fastest aggressive starts if it stumbles early.</p>

<h2>Iconic Leaders and archetypes</h2>
<p>Green has long been defined by tempo Leaders such as <strong>Bonney</strong> (DON!! and
rest tricks), <strong>Hancock</strong>, <strong>Doflamingo</strong> and
<strong>Bullet</strong>, plus two-colour builds that splash Green for its control tools.
Check the <a href="/meta">Meta Decks</a> page for what's performing now.</p>

<h2>Is Green for you?</h2>
<p>If you enjoy out-manoeuvring your opponent rather than simply out-racing them, Green is a
great fit. Build a tempo-focused list in the <a href="/deck-builder">Deck Builder</a> and pair
it with the ideas in <a href="/guides/understanding-the-meta">Understanding the Meta</a>.</p>
""",
    },
    {
        "slug": "blue-deck-guide",
        "title": "Blue Decks Explained",
        "h1": "Blue Decks Explained: Bounce and Control in the One Piece Card Game",
        "desc": "Blue controls the board by bouncing characters back to hand or deck and "
                "disrupting plans. Learn the Blue game plan, strengths, weaknesses and Leaders.",
        "lead": "The colour of control — win by resetting your opponent's board and dictating the long game.",
        "updated": "2026-12-22",
        "body": """
<p>Blue is the classic control colour. Rather than racing, Blue <strong>bounces</strong>
characters back to their owner's hand or deck, disrupts the opponent's plan, and wins the long
game. It's the thinking player's colour. Browse Blue cards in the
<a href="/database">Card Database</a>.</p>

<h2>What Blue wants to do</h2>
<p>Blue's plan is to <strong>reset the board on its own terms</strong>. Returning a character
to hand costs your opponent the DON!! and the tempo they spent to play it, and returning it to
the bottom of the deck can be even stronger. Blue grinds the game into the late turns, where
its powerful finishers and full hand take over.</p>

<h2>Signature tools</h2>
<ul>
<li><strong>Bounce effects</strong> — return a character to hand or to the top/bottom of the deck.</li>
<li><strong>Cost manipulation</strong> — temporarily lower a character's cost so a bounce or
removal effect can hit it.</li>
<li><strong>Hand and deck disruption</strong> to slow the opponent down.</li>
<li><strong>Big late-game characters</strong> that dominate once the game slows.</li>
</ul>

<h2>Strengths and weaknesses</h2>
<p><strong>Strengths:</strong> superb at dismantling fragile, go-wide boards and at grinding
opponents out of resources. Blue is flexible and answers a huge range of threats.</p>
<p><strong>Weaknesses:</strong> bounce is temporary — a returned character can simply be
replayed — so Blue can lose to decks that flood the board faster than it can reset, or to
threats that are cheap to recast. It also asks more of the pilot than most colours.</p>

<h2>Iconic Leaders and archetypes</h2>
<p>Blue is home to control staples like <strong>Doflamingo</strong>,
<strong>Crocodile</strong>, <strong>Cavendish</strong> and <strong>Nami</strong>-style builds,
and it frequently pairs with other colours for extra removal or aggression. See the current
<a href="/meta">Meta Decks</a> for live examples.</p>

<h2>Is Blue for you?</h2>
<p>If you like long games and out-resourcing your opponent, Blue rewards you. Draft a control
shell in the <a href="/deck-builder">Deck Builder</a>, make sure you have enough early defence,
and study <a href="/guides/how-to-read-a-card">how to read a card</a> so you always know which
effect answers which threat.</p>
""",
    },
    {
        "slug": "purple-deck-guide",
        "title": "Purple Decks Explained",
        "h1": "Purple Decks Explained: DON!! Ramp in the One Piece Card Game",
        "desc": "Purple's identity is DON!! manipulation — ramping extra energy to cast huge "
                "characters early. Learn the Purple plan, strengths, weaknesses and Leaders.",
        "lead": "The colour of raw power — win by generating extra DON!! and dropping game-ending threats ahead of schedule.",
        "updated": "2026-12-22",
        "body": """
<p>Purple is the ramp colour, built around the game's energy system. By
<strong>manipulating DON!!</strong> — generating extra, or returning it from the field for
value — Purple plays its biggest characters sooner than anyone else. If you love slamming huge
threats, this is your colour. Browse Purple cards in the
<a href="/database">Card Database</a>.</p>

<h2>What Purple wants to do</h2>
<p>Purple's plan is <strong>ramp then overwhelm</strong>. Where most decks gain one DON!! per
turn, Purple finds ways to add more, letting it cast expensive, powerful characters a turn or
two early. Other Purple Leaders take the opposite route — paying DON!! back from the field to
fuel strong abilities. Either way, the pay-off is board presence your opponent can't match.</p>

<h2>Signature tools</h2>
<ul>
<li><strong>DON!! ramp</strong> — effects that add extra DON!! to accelerate your game.</li>
<li><strong>DON!! "payment" abilities</strong> — returning DON!! from the field to trigger
powerful effects.</li>
<li><strong>Expensive finishers</strong> — high-cost characters that end games.</li>
<li><strong>Payoffs for a big hand or big board</strong> after you've ramped out.</li>
</ul>

<h2>Strengths and weaknesses</h2>
<p><strong>Strengths:</strong> unmatched raw power and explosive turns. A good Purple draw puts
a threat on the board that the opponent simply can't deal with.</p>
<p><strong>Weaknesses:</strong> ramping can leave you <em>light on early defence</em>. If you
spend turns setting up and your opponent rushes, you can fall behind on Life before your big
plays come online. Hands that don't find ramp can also stumble.</p>

<h2>Iconic Leaders and archetypes</h2>
<p>Purple's signature Leaders include <strong>Kaido</strong>, purple
<strong>Luffy</strong>, <strong>Doflamingo</strong> and <strong>Big Mom (Linlin)</strong> —
each built around pushing DON!! advantage into overwhelming threats. The strongest build
changes set to set, so check the <a href="/meta">Meta Decks</a> page.</p>

<h2>Is Purple for you?</h2>
<p>If you want the biggest, flashiest plays in the game, try Purple. Build a ramp curve in the
<a href="/deck-builder">Deck Builder</a> — enough acceleration to get ahead, plus a little
early defence so you survive to use it — and refine with <a href="/guides/deck-building-basics">Deck-Building
Basics</a>.</p>
""",
    },
    {
        "slug": "black-deck-guide",
        "title": "Black Decks Explained",
        "h1": "Black Decks Explained: Removal and Cost-Down in the One Piece Card Game",
        "desc": "Black controls the game with removal, cost reduction and lock effects. Learn "
                "the Black game plan, its strengths, weaknesses and key Leaders.",
        "lead": "The colour of control-and-removal — win by shrinking, locking and K.O.-ing everything the opponent plays.",
        "updated": "2026-12-22",
        "body": """
<p>Black is the removal specialist. Its trick is to <strong>lower the cost</strong> of the
opponent's characters and then K.O. them, while locking down whatever it can't remove. Black
is patient, defensive and relentless. Browse Black cards in the
<a href="/database">Card Database</a>.</p>

<h2>What Black wants to do</h2>
<p>Black's plan is <strong>answer everything and grind the opponent out</strong>. Many removal
effects only hit cheaper characters, so Black first <em>reduces</em> a target's cost, then
K.O.s it. On top of that it has "lock" effects that stop characters attacking or blocking,
letting Black control the board turn after turn until the opponent runs dry.</p>

<h2>Signature tools</h2>
<ul>
<li><strong>Cost reduction</strong> — lower an opponent's character's cost so removal can reach it.</li>
<li><strong>K.O. and removal</strong> — a deep toolbox of ways to clear the board.</li>
<li><strong>Lock effects</strong> — stop a character attacking or blocking.</li>
<li><strong>Defensive bodies and counters</strong> to survive the early game.</li>
</ul>

<h2>Strengths and weaknesses</h2>
<p><strong>Strengths:</strong> the best dedicated removal in the game. Black can answer threats
one-for-one all day and is excellent against decks that rely on a key character.</p>
<p><strong>Weaknesses:</strong> Black can be <em>reactive</em> — if it spends every turn
answering, it needs its own way to win before the game runs long. It can also be pressured by
very wide boards that present more threats than it has answers.</p>

<h2>Iconic Leaders and archetypes</h2>
<p>Black is defined by removal-first Leaders such as <strong>Moria</strong>,
<strong>Kuzan (Aokiji)</strong>, <strong>Lucci</strong> and <strong>Smoker</strong>, and it is
a popular second colour thanks to its clean removal. For live builds, see the
<a href="/meta">Meta Decks</a> page.</p>

<h2>Is Black for you?</h2>
<p>If you enjoy having an answer for everything, Black is deeply satisfying. Build a
removal-heavy list in the <a href="/deck-builder">Deck Builder</a>, include a reliable win
condition, and use <a href="/guides/understanding-the-meta">Understanding the Meta</a> to know
which threats you most need to answer.</p>
""",
    },
    {
        "slug": "yellow-deck-guide",
        "title": "Yellow Decks Explained",
        "h1": "Yellow Decks Explained: Life and Big Swings in the One Piece Card Game",
        "desc": "Yellow plays with Life, manipulates the top of the deck and delivers huge "
                "game-ending swings. Learn the Yellow plan, strengths, weaknesses and Leaders.",
        "lead": "The colour of comebacks — win from behind with Life manipulation, trigger power and one enormous turn.",
        "updated": "2026-12-22",
        "body": """
<p>Yellow is the trickiest and most explosive colour. It plays with its own
<strong>Life</strong>, manipulates the top of the deck, and specialises in enormous,
game-ending swings — often from a losing position. Browse Yellow cards in the
<a href="/database">Card Database</a>.</p>

<h2>What Yellow wants to do</h2>
<p>Yellow's plan is to <strong>turn Life into a resource and win in one big burst</strong>.
Where other colours fear losing Life, Yellow often <em>wants</em> cards in its Life area —
playing cards straight from Life, or setting up powerful <a href="/guides/how-to-read-a-card">Trigger</a>
effects. Many Yellow decks look behind, then win out of nowhere with a single huge turn.</p>

<h2>Signature tools</h2>
<ul>
<li><strong>Life manipulation</strong> — adding cards to your Life, or playing cards from it.</li>
<li><strong>Top-of-deck control</strong> — arranging what you'll draw or trigger next.</li>
<li><strong>Triggers</strong> — bonus effects that fire from Life, rewarding you for taking hits.</li>
<li><strong>Finishers</strong> that close the game in a single explosive attack step.</li>
</ul>

<h2>Strengths and weaknesses</h2>
<p><strong>Strengths:</strong> unmatched comeback potential and a high skill ceiling. Yellow
can steal games that look lost and punishes opponents who over-commit to a race.</p>
<p><strong>Weaknesses:</strong> it's the hardest colour to pilot well — the timing and
sequencing matter a lot — and some Yellow plans are inconsistent if the pieces don't line up.
Fast, disruptive decks can end the game before Yellow sets up its big turn.</p>

<h2>Iconic Leaders and archetypes</h2>
<p>Yellow's defining Leaders include <strong>Katakuri</strong> (top-deck control),
<strong>Enel</strong>, <strong>Yamato</strong> and <strong>Big Mom (Linlin)</strong>, each
built around Life and trigger synergies. The best current list is always on the
<a href="/meta">Meta Decks</a> page.</p>

<h2>Is Yellow for you?</h2>
<p>If you love outplaying opponents and pulling off dramatic comebacks, Yellow is the most
rewarding colour to master. Build a Life-and-trigger list in the
<a href="/deck-builder">Deck Builder</a>, and practise the sequencing — then read
<a href="/guides/deck-building-basics">Deck-Building Basics</a> to round out the deck.</p>
""",
    },
    {
        "slug": "don-explained",
        "title": "DON!! Explained",
        "h1": "DON!! Explained: The Energy System of the One Piece Card Game",
        "desc": "DON!! is the energy that powers every play in the One Piece Card Game. Learn how "
                "you gain it, spend it, and attach it to attack for +1000 power.",
        "lead": "Everything the DON!! deck does — the resource that decides what you can play and how hard you hit.",
        "updated": "2026-12-22",
        "body": """
<p>Every card you play and every ability you use is paid for with <strong>DON!!</strong>. It's
the engine of the One Piece Card Game, and understanding it is the difference between a hand
that flows and a hand that stalls. Here's how DON!! works.</p>

<h2>Your DON!! deck</h2>
<p>Separate from your 50-card deck, you have a <strong>DON!! deck of ten identical DON!!
cards</strong>. These never change — they're pure energy. During the game you move them from
the DON!! deck into your cost area, where they power your plays.</p>

<h2>Gaining DON!! each turn</h2>
<p>In your DON!! phase you add DON!! from your DON!! deck to your cost area — normally
<strong>two per turn</strong>. The one exception: the player who goes <em>first</em> adds only
<strong>one</strong> DON!! on their very first turn (and also skips their draw that turn) to
balance the advantage of acting first. Because the deck holds ten DON!!, your maximum is ten
on the field at once.</p>

<h2>Spending DON!!</h2>
<p>You spend active DON!! to pay the <strong>cost</strong> of Characters, Events and Stages,
and to pay for abilities that have a cost. Spent (rested) DON!! stand back up at the start of
your next turn, so your energy refreshes every turn — you're never permanently "out".</p>

<h2>Attaching DON!! for power</h2>
<p>DON!!'s second, crucial use: you can <strong>give a DON!! card to your Leader or a
Character</strong> to add <strong>+1000 power for the turn</strong>. This is how small
attackers punch above their weight and how you push through blockers. Attached DON!! return to
your cost area at the end of the turn. Deciding when to attach DON!! to attack versus holding
it to play cards is one of the core skills of the game.</p>

<h2>Why it matters strategically</h2>
<p>DON!! is tempo. Spending efficiently — using as much of your DON!! as possible each turn —
keeps you ahead. Some colours bend these rules: <a href="/guides/purple-deck-guide">Purple
decks</a> ramp extra DON!! to cast huge threats early, or pay DON!! back from the field to fuel
abilities. Once you internalise DON!!, read <a href="/guides/deck-building-basics">Deck-Building
Basics</a> to build a curve your energy can actually keep up with.</p>
""",
    },
    {
        "slug": "keywords-and-abilities",
        "title": "Keywords and Abilities Explained",
        "h1": "One Piece Card Game Keywords and Abilities Explained",
        "desc": "Rush, Blocker, Double Attack, Banish, Trigger and the timing tags like [On Play] "
                "— a plain-English glossary of One Piece Card Game keywords.",
        "lead": "A glossary of the keywords and timing tags you'll meet on cards, in plain English.",
        "updated": "2026-12-22",
        "body": """
<p>One Piece cards use a small set of <strong>keywords</strong> and <strong>timing tags</strong>
to save space. Learn these and you can read almost any card at a glance. Each one appears on
real cards in the <a href="/database">Card Database</a>.</p>

<h2>Combat keywords</h2>
<ul>
<li><strong>Rush</strong> — the character can attack the turn it's played (normally characters
can't attack the turn they arrive).</li>
<li><strong>Blocker</strong> — during your opponent's attack, you may rest this character to
make it the target instead, protecting your Leader or another character.</li>
<li><strong>Double Attack</strong> — when this character's attack hits, it deals
<strong>two</strong> Life damage instead of one.</li>
<li><strong>Banish</strong> — when this character deals damage, the Life card is sent to the
trash instead of going to hand, so your opponent gets no card and no Trigger.</li>
</ul>

<h2>Life and triggers</h2>
<ul>
<li><strong>Trigger</strong> — some Life cards have a [Trigger] effect that you may use when
the card is flipped from your Life area. See <a href="/guides/life-and-triggers">Life and
Triggers</a> for the full picture.</li>
</ul>

<h2>Timing tags — when an effect happens</h2>
<ul>
<li><strong>[On Play]</strong> — fires when the card enters play.</li>
<li><strong>[When Attacking]</strong> — fires when the card declares an attack.</li>
<li><strong>[On Block]</strong> — fires when the card is used as a Blocker.</li>
<li><strong>[On K.O.]</strong> — fires when the card is knocked out.</li>
<li><strong>[Activate: Main]</strong> — you may use it during your own Main phase.</li>
<li><strong>[End of Turn]</strong> — fires at the end of the turn.</li>
<li><strong>[Counter]</strong> — can only be used from your hand during your opponent's attack.</li>
</ul>

<h2>Conditions and costs</h2>
<ul>
<li><strong>[Once Per Turn]</strong> — the effect can be used only once each turn.</li>
<li><strong>[DON!! ×N]</strong> — a requirement: the effect only works if you have N or more
DON!! cards <em>attached</em> to this card or Leader.</li>
<li><strong>[Your Turn] / [Opponent's Turn]</strong> — the effect only applies during that turn.</li>
</ul>

<h2>Reading it all together</h2>
<p>Most cards combine a timing tag with an effect — for example "[On Play] Draw 1 card." Open
any card in the <a href="/database">Card Database</a> and you'll see these in action, then
revisit <a href="/guides/how-to-read-a-card">How to Read a Card</a> to tie it together.</p>
""",
    },
    {
        "slug": "defending-and-counters",
        "title": "How to Defend: Counters and Blockers",
        "h1": "How to Defend in the One Piece Card Game: Counters, Blockers and Life",
        "desc": "Defence wins games. Learn how blockers, counter values and counter events work, "
                "and how to protect your Life in the One Piece Card Game.",
        "lead": "The other half of the game — how to survive attacks using blockers, counters and your Life.",
        "updated": "2026-12-22",
        "body": """
<p>New players spend all their energy attacking and forget they also have to
<strong>defend</strong>. Good defence is what keeps your Life intact long enough to win. Here's
how to stop attacks from getting through.</p>

<h2>What happens during an attack</h2>
<p>When your opponent attacks, they pick an attacker and a target (your Leader or one of your
rested characters). The attack succeeds if the attacker's power is <strong>equal to or higher
than</strong> the defender's. Your job is to change that maths — or redirect the attack
entirely.</p>

<h2>Blockers</h2>
<p>A character with <strong>Blocker</strong> can be rested to become the target instead,
soaking a hit meant for your Leader. A well-timed Blocker can absorb your opponent's biggest
attacker or buy you the turn you need. The trade-off: a rested Blocker can't attack on your
next turn, and it can be attacked itself.</p>

<h2>Counter values and counter events</h2>
<p>This is the defence most beginners miss. Many cards have a red <strong>Counter</strong>
value. During your opponent's attack you can <strong>discard that card from your hand</strong>
to add its counter power to whoever is defending — often enough to make the attack fail. Some
<strong>Event</strong> cards also have [Counter] effects you can play from hand mid-attack for
an even bigger swing. Holding one or two counters in hand is often better than playing
everything out.</p>

<h2>Using your Life wisely</h2>
<p>Your <strong>Life</strong> is also a defensive resource. Taking a hit isn't always bad —
you draw the Life card into your hand (and might get a <a href="/guides/life-and-triggers">Trigger</a>).
The danger is <strong>lethal</strong>: once your Life is gone, the next successful attack ends
the game. Learn to let small attacks through early and save your counters for the hits that
actually matter.</p>

<h2>Practise defending</h2>
<p>When you build in the <a href="/deck-builder">Deck Builder</a>, make sure your deck has
enough counter values and a blocker or two — not just attackers. A deck that can't defend loses
the long game. For more on reading those numbers, see
<a href="/guides/how-to-read-a-card">How to Read a Card</a>.</p>
""",
    },
    {
        "slug": "mulligans-and-opening-hands",
        "title": "Mulligans and Opening Hands",
        "h1": "Mulligans and Opening Hands in the One Piece Card Game",
        "desc": "Should you keep or mulligan your opening hand? Learn the mulligan rule and how "
                "to judge a keepable hand in the One Piece Card Game.",
        "lead": "Your first decision every game — how the mulligan works and which hands to keep.",
        "updated": "2026-12-22",
        "body": """
<p>Every game begins with a small but important decision: keep your opening hand, or take a
<strong>mulligan</strong>. Getting this right wins more games than almost any single card
choice.</p>

<h2>How the mulligan works</h2>
<p>After both players draw their opening <strong>five cards</strong>, each player may choose to
<strong>redraw all five once</strong>. You shuffle your original five back and draw a fresh
five — you can't pick and choose which to keep, it's all or nothing, and only once. So the
question is simple: is this hand good enough to keep?</p>

<h2>What makes a keepable hand</h2>
<p>A good opening hand usually has:</p>
<ul>
<li><strong>Early plays</strong> — at least one or two cheap cards (cost 1–3) so you can act in
the first couple of turns.</li>
<li><strong>A workable curve</strong> — not five expensive cards you can't cast for ages.</li>
<li><strong>Some interaction or defence</strong> — a counter or blocker so you aren't helpless
if your opponent comes out fast.</li>
</ul>
<p>If your five cards let you do <em>something</em> on turns 1–3 and aren't clogged with
high-cost cards, keep. If every card costs 5+ or you have no early play at all, mulligan.</p>

<h2>Going first vs going second</h2>
<p>Remember the first player skips their first draw and adds only one DON!! that turn (see
<a href="/guides/don-explained">DON!! Explained</a>), so they're slightly behind on cards — a
reason to value a hand that uses DON!! efficiently. The second player draws normally and is
often happy to keep slightly slower hands that pay off a turn later.</p>

<h2>Don't over-mulligan</h2>
<p>A fresh five isn't guaranteed to be better — sometimes you trade a decent hand for a worse
one. Keep hands that have a plan, even an imperfect one, and only mulligan hands that genuinely
can't function. As you learn your deck in the <a href="/deck-builder">Deck Builder</a>, you'll
get a feel for exactly which cards you need to see early.</p>
""",
    },
    {
        "slug": "life-and-triggers",
        "title": "Life and Triggers Explained",
        "h1": "Life and Triggers Explained in the One Piece Card Game",
        "desc": "How Life works as both your health and a resource, and how Trigger effects can "
                "swing a game when you take damage in the One Piece Card Game.",
        "lead": "Your Life is your health bar and a hidden resource — here's how it works, triggers included.",
        "updated": "2026-12-22",
        "body": """
<p>Your <strong>Life</strong> is how you lose the game — but it's also a resource you can use.
Understanding it (and the <strong>Triggers</strong> hiding inside it) is key to both defending
and closing out games.</p>

<h2>Where Life comes from</h2>
<p>At the start of the game you set aside a number of cards from the top of your deck, face
down, equal to the <strong>Life value printed on your Leader</strong> (often 4 or 5). That
stack is your Life. You don't know what's in it — they're cards from your own deck.</p>

<h2>Taking damage</h2>
<p>When an attack gets through, you normally lose one Life card: you take the top card of your
Life area <strong>into your hand</strong>. So taking a hit actually gives you a card — which is
why letting small attacks through early isn't always bad. Once your Life reaches zero, the
<strong>next</strong> successful attack ends the game.</p>

<h2>Triggers</h2>
<p>Some cards have a <strong>[Trigger]</strong> effect printed on them. When such a card is
flipped from your Life by taking damage, you <em>may</em> use that Trigger effect for free
before the card goes to your hand — playing a character, K.O.-ing an attacker, or more. A lucky
Trigger can completely swing a turn, which is why racing an opponent down to their last Life
isn't risk-free.</p>

<h2>When damage skips the Trigger</h2>
<p>Two things change the maths. <strong>Double Attack</strong> takes two Life cards in one hit,
and <strong>Banish</strong> sends the Life card to the trash instead of your hand — meaning no
card <em>and</em> no Trigger. Decks built around these keywords aim to close games before your
Life can help you.</p>

<h2>Life as a resource</h2>
<p>Strong players treat Life as something to spend. <a href="/guides/yellow-deck-guide">Yellow
decks</a> take this furthest, actively adding to and playing from their Life. For everyone else,
the lesson is balance: don't panic at the first hit, but know exactly how many attacks you can
survive. For how to stop those attacks, read <a href="/guides/defending-and-counters">How to
Defend</a>.</p>
""",
    },
    {
        "slug": "first-budget-deck",
        "title": "Building Your First Budget Deck",
        "h1": "Building Your First Budget Deck in the One Piece Card Game",
        "desc": "You don't need expensive cards to play well. Learn how to build a competitive "
                "One Piece Card Game deck on a budget, starting from a Starter Deck.",
        "lead": "How to get a genuinely competitive deck without spending a fortune.",
        "updated": "2026-12-22",
        "body": """
<p>One of the best things about the One Piece Card Game is that you don't need the rarest cards
to win. The game is balanced around <strong>playability, not price</strong> — a cheap common
can be a format staple. Here's how to build a strong deck on a budget.</p>

<h2>Start with a Starter Deck</h2>
<p>The cheapest, easiest entry is a pre-built <strong>Starter Deck</strong> (the ST-series).
For the price of a few booster packs you get a complete, tournament-legal 50-card deck plus its
Leader — ready to play out of the box. See <a href="/guides/starter-decks-explained">which
starter deck to buy first</a> for help choosing.</p>

<h2>Upgrade with cheap singles, not packs</h2>
<p>Once you've played a few games, upgrade by buying the specific <strong>single cards</strong>
your deck wants, rather than gambling on booster packs. Most of the cards that make a deck good
are commons, uncommons and rares that cost very little. Use the <a href="/market">Market
Watch</a> page to see what each card actually costs before you buy.</p>

<h2>Spend where it counts</h2>
<p>Put your budget into the cards you'll play in <em>every</em> game — your consistent early
plays, your counters and your key characters. Don't spend on expensive alternate-art versions
for competitive play: a standard-art copy is identical on the table (more on this in
<a href="/guides/rarities-and-variants">Rarities and Alternate Art</a>).</p>

<h2>Plan before you buy</h2>
<p>Build the full 50 in the free <a href="/deck-builder">Deck Builder</a> first, then price it
up. That way you only buy cards you've already decided you need, and you can test swaps for free
before spending anything. Check what strong players run on the <a href="/meta">Meta Decks</a>
page and copy the cheap, core pieces first.</p>

<h2>Grow over time</h2>
<p>A good budget deck is a foundation, not a dead end. Add a few upgrades after each set,
following <a href="/guides/deck-building-basics">Deck-Building Basics</a>, and you'll have a
competitive deck for a fraction of what people assume the game costs.</p>
""",
    },
    {
        "slug": "starter-decks-explained",
        "title": "Which Starter Deck to Buy First",
        "h1": "Which One Piece Card Game Starter Deck Should You Buy First?",
        "desc": "Starter Decks are the best way into the One Piece Card Game. Learn what they "
                "include, how they differ, and how to choose your first one.",
        "lead": "The best entry point to the game — what Starter Decks are and how to pick yours.",
        "updated": "2026-12-22",
        "body": """
<p>If you're just starting out, a <strong>Starter Deck</strong> is almost always the right first
purchase. They're cheap, complete and ready to play. Here's how they work and how to choose.</p>

<h2>What's in a Starter Deck</h2>
<p>Each Starter Deck (the <strong>ST-series</strong>) is a pre-built, tournament-legal
<strong>50-card deck plus its Leader</strong>, usually focused on a single colour and theme.
You don't need to build anything — open it and play. Most also include a handful of useful
cards that fit into other decks later.</p>

<h2>How Starter Decks differ</h2>
<p>Each one is built around a theme — a specific crew, a colour, or a playstyle. Some are
aggressive, some defensive, some combo-focused. They're designed to teach their colour's
identity, so your choice is really a choice of <strong>how you want to play</strong>. If you're
unsure what each colour feels like, read the colour guides — for example
<a href="/guides/red-deck-guide">Red</a> (aggression) or <a href="/guides/blue-deck-guide">Blue</a>
(control).</p>

<h2>How to choose your first one</h2>
<ul>
<li><strong>Pick a colour you like the sound of</strong> — aggression (Red), tempo (Green),
control (Blue), ramp (Purple), removal (Black) or comebacks (Yellow).</li>
<li><strong>Pick a crew or character you love</strong> from the anime — half the fun is playing
your favourites.</li>
<li><strong>Check it's current</strong> — browse the available ST decks and their cards in the
<a href="/database">Card Database</a>.</li>
</ul>

<h2>Two starters are even better</h2>
<p>Many players buy <strong>two</strong> Starter Decks so they can teach a friend and play
straight away. Two different colours also give you more cards to experiment with when you start
building your own lists.</p>

<h2>After your starter</h2>
<p>Once you're comfortable, upgrade cheaply with singles (see <a href="/guides/first-budget-deck">Building
Your First Budget Deck</a>) and plan changes in the <a href="/deck-builder">Deck Builder</a>.
A Starter Deck plus a few well-chosen singles is a genuinely competitive deck.</p>
""",
    },
    {
        "slug": "rarities-and-variants",
        "title": "Rarities and Alternate Art Explained",
        "h1": "One Piece Card Game Rarities and Alternate Art Explained",
        "desc": "C, UC, R, SR, SEC, Leader and Promo — plus parallel alternate arts and manga "
                "rares. A clear guide to One Piece Card Game rarities and variants.",
        "lead": "What all those rarity letters mean, and why the same card can exist in several versions.",
        "updated": "2026-12-22",
        "body": """
<p>The same One Piece card can exist in several versions at wildly different prices — yet be
identical in a game. Here's what the rarities mean and why alternate arts cost what they do.</p>

<h2>The standard rarities</h2>
<ul>
<li><strong>C — Common</strong> and <strong>UC — Uncommon</strong>: the backbone of every set,
and often the backbone of strong decks too.</li>
<li><strong>R — Rare</strong> and <strong>SR — Super Rare</strong>: stronger or flashier cards;
many top-tier characters sit here.</li>
<li><strong>SEC — Secret Rare</strong>: the rarest pulls in a set, often the chase cards.</li>
<li><strong>L — Leader</strong>: the Leader cards that head your deck.</li>
<li><strong>P — Promo</strong>: cards given out at events, in products or as prizes.</li>
</ul>

<h2>Alternate art and parallels</h2>
<p>Here's the key idea: many cards also come in an <strong>alternate-art ("parallel")</strong>
version — the same card number and the same rules, but with different, usually fancier artwork
and foiling. There are also special treatments like <strong>manga-style</strong> art. A
parallel plays <em>exactly</em> the same as the standard version; you're paying purely for the
art and the collectibility.</p>

<h2>Why this matters for your wallet</h2>
<p>Because a parallel is identical on the table, you never <strong>need</strong> the expensive
version to compete. For play, buy the cheapest printing of the card number you need. For
collecting, the alternate arts of popular cards are the trophies — and the priciest. Our
<a href="/market">Market Watch</a> page lets you compare printings of the same card side by
side.</p>

<h2>Reading a card's code</h2>
<p>Every card has a code like <strong>OP01-001</strong> — the set and number. Parallels share
the base number, which is why our <a href="/database">Card Database</a> can show you every
version of a card in one place. For more on card details, see
<a href="/guides/how-to-read-a-card">How to Read a Card</a>.</p>

<h2>Collect what you love</h2>
<p>There's no wrong way to enjoy this. Some players only ever buy cheap playable copies; others
chase the beautiful alternate arts of their favourite characters. Just remember the golden
rule: <strong>rarity is about art and scarcity, not power</strong>.</p>
""",
    },
    {
        "slug": "what-makes-a-card-valuable",
        "title": "What Makes a Card Valuable",
        "h1": "What Makes a One Piece Card Valuable?",
        "desc": "Why do some One Piece cards cost cents and others hundreds? Learn the real "
                "drivers of card value: playability, rarity, art and scarcity.",
        "lead": "The four things that actually move a card's price — and how to spot value early.",
        "updated": "2026-12-22",
        "body": """
<p>Open two cards from the same set and one might be worth cents, the other hundreds. Price
isn't random — it comes down to a handful of factors. Understanding them helps you buy smart and
spot which cards might rise. Track live prices on <a href="/market">Market Watch</a>.</p>

<h2>1. Playability (the biggest driver)</h2>
<p>The number-one price driver is simple: <strong>is the card good in competitive decks?</strong>
A card that every top deck wants four copies of will hold value even at a common rarity. When a
card starts showing up on the <a href="/meta">Meta Decks</a> page, demand — and price — tends to
follow.</p>

<h2>2. Rarity and print treatment</h2>
<p>Rarer cards are simply harder to pull, so they cost more to acquire. <strong>Secret
Rares</strong> and <strong>alternate-art parallels</strong> of desirable characters command the
biggest premiums — see <a href="/guides/rarities-and-variants">Rarities and Alternate Art</a>
for how these versions work.</p>

<h2>3. Artwork and character popularity</h2>
<p>This is a One Piece game, so <strong>the character and the art matter</strong>. A gorgeous
alternate art of a fan-favourite like Luffy, Zoro or Ace can be worth far more than a mechanically
stronger card of a minor character. Collector demand is real demand.</p>

<h2>4. Scarcity and reprints</h2>
<p>Older cards from smaller print runs are harder to find, which supports their price —
<strong>unless they get reprinted</strong>. A reprint suddenly increases supply and usually
pushes the price of older copies down. Promotional and event-only cards stay scarce, which is
why some promos hold value well.</p>

<h2>Prices move with the meta</h2>
<p>The most important thing to remember: <strong>value isn't fixed</strong>. A new set can make
an old card great (price up) or power-creep it out of the meta (price down), and bans or
restrictions move prices overnight. If you treat cards partly as an investment, watch the
<a href="/market">Market Watch</a> and <a href="/spoilers">New &amp; Upcoming Cards</a> pages,
and read <a href="/guides/understanding-the-meta">Understanding the Meta</a> to see shifts
coming before they hit the price.</p>
""",
    },
]
