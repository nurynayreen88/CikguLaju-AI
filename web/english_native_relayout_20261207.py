"""Re-layout a real, authenticated native English RPH without changing its content.

Only recognised Word table structure may be transformed. Changes never affect
standards, references, quota, Telegram source records or KP2027.
"""
from io import BytesIO
import hashlib
import json
import os
import re
from zipfile import BadZipFile

from web.english_y5_reviewed_web_20261207 import render_word

FLAG="CIKGULAJU_KSSR_ENGLISH_NATIVE_RELAYOUT_ENABLED"
YEARS=(2,3,4,6)
_META={
    "Subject", "Year / Form", "Date", "Day", "Time", "Class", "Number of Pupils", "Topic",
    "Main Content Standard", "Main Learning Standard", "Complementary Content Standard",
    "Complementary Learning Standard", "Learning Objectives", "Success Criteria",
    "Prior Knowledge", "Teaching and Learning Materials", "Assessment",
}
_MAP={
    "Cross-Curricular Elements / Values":"CCE / Values",
    "HOTS / 21st Century Learning":"HOTS / 21st Century Skills",
}
_PHASES=("Set Induction","Main Activities","Closure")
_FOOTER=("Remedial / Enrichment","Reflection")

def applicable(selected):
    return (
        selected.get("subject")=="ENGLISH"
        and type(selected.get("year")) is int and selected["year"] in YEARS
        and selected.get("source")=="existing-standalone-rph"
        and str(selected.get("selection") or "").startswith(f"e-{selected['year']}-")
        and os.environ.get(FLAG,"1")=="1"
    )

def _pairs(rows):
    result={}
    for row in rows:
        if len(row.cells)!=2:
            raise ValueError("Unrecognised native metadata table")
        label=row.cells[0].text.strip()
        if label in result or not label:
            raise ValueError("Ambiguous native label")
        result[label]=row.cells[1].text
    return result

def _parse_reviewed_y2_grid(doc, lesson):
    if len(doc.tables)!=4 or [p.text.strip() for p in doc.paragraphs if p.text.strip()]!=['DAILY LESSON PLAN']:
        raise ValueError('Unknown source shape')
    from docx.oxml.ns import qn
    if any(el.tag in {qn('w:'+x) for x in ('hyperlink','drawing','object','sdt','fldSimple')} for el in doc.element.body.iter()):
        raise ValueError('Native content cannot be moved losslessly')
    head,body,mid,foot=doc.tables
    if len(head.rows)!=1 or len(head.rows[0].cells)!=2:raise ValueError('Unexpected header')
    teacher_fields = ("Class", "Date", "Day", "Time", "Number of Pupils")
    hdr={}
    for c,expected in zip(head.rows[0].cells,({'Subject','Year / Form','Topic'},set(teacher_fields))):
        group={}
        for p in c.paragraphs:
            label,s,val=p.text.partition('\t')
            if not s or label not in expected or label in group:raise ValueError('Invalid header field')
            group[label]=val
        if set(group)!=expected:raise ValueError('Incomplete header')
        hdr.update(group)
    fields=_pairs(body.rows)
    if set(fields)&set(hdr) or not _META.issubset(set(hdr)|set(fields)) or not (set(hdr)|set(fields)) <= (_META|set(_MAP)):
        raise ValueError('Unexpected information fields')
    if hdr['Subject'].strip()!='English' or hdr['Year / Form'].strip()!='Year 2':
        raise ValueError('Subject or year differs')
    hdr.update({_MAP.get(k,k):v for k,v in fields.items()})
    if len(mid.rows)!=4 or tuple(c.text.strip() for c in mid.rows[0].cells)!=('Phase','Teaching and Learning Activities','Notes'):
        raise ValueError('Unexpected activity grid')
    phases=[]
    for target,r in zip(_PHASES,mid.rows[1:]):
        if len(r.cells)!=3 or r.cells[0].text.strip()!=target:raise ValueError('Unknown phase')
        phases.append({'label':target,'activity':r.cells[1].text,'notes':r.cells[2].text})
    footer=_pairs(foot.rows)
    if tuple(footer)!=_FOOTER:raise ValueError('Unexpected footer')
    phases_main=phases[1]['activity']
    hits=re.findall(r'(?m)^Activity\s+(\d+)\b',phases_main)
    if hits!=['1','2']:raise ValueError('Unknown activity count')
    result=json.dumps({k:v for k,v in hdr.items() if k not in teacher_fields},ensure_ascii=False,sort_keys=True)
    body_fingerprint=hashlib.sha256((result+phases_main).encode()).hexdigest()

    recipe = _Y2_EDITORIAL[lesson]
    if body_fingerprint != recipe["pin"]:
        raise ValueError("Approved Y2 lesson source changed")
    titles = re.findall(r"(?m)^Activity [12] [^\n]+", phases_main)
    if len(titles) != 2:
        raise ValueError("Invalid pilot activity headings")
    phases[1]["activity"] = "\n".join(
        item for title, pair in zip(recipe.get("titles", titles) + ["Activity 3 — Check progress"], recipe["steps"])
        for item in (title, *pair)
    )
    hdr["Prior Knowledge"] = recipe["prior"]
    if "materials" in recipe:
        hdr["Teaching and Learning Materials"] = recipe["materials"]
    if "objectives" in recipe:
        hdr["Learning Objectives"] = recipe["objectives"]
        hdr["Success Criteria"] = recipe["criteria"]
        footer["Reflection"] = recipe["reflection"]
    if "opening" in recipe:
        phases[0]["activity"] = recipe["opening"]
    if "closure" in recipe:
        phases[2]["activity"] = recipe["closure"]
    hdr["Assessment"] = hdr["Success Criteria"]
    footer["Remedial / Enrichment"] = recipe["diff"]
    for phase, note in zip(phases, ("5 min", "50 min", "5 min")):
        phase["notes"] = note
    return {
        "header": [{"label": k, "value": v} for k, v in hdr.items()],
        "phases": phases,
        "footer": [{"label": k, "value": v} for k, v in footer.items()],
    }



# Exact native Word body fingerprints for individually reviewed source layouts.
_Y2_EDITORIAL = {1: {'pin': '12164b4b77f0be8cf3ae9700594580f76eac42c7d0d988df0e11420640057614',
     'prior': '60 minutes. Model: My name is Sara. I am eight years old. I like drawing. Frames: My name is ____. I '
              'am ____ years old. I like ____. Word bank: reading, drawing, football, swimming, music.',
     'steps': (('Teacher reads Sara’s model and shows capitals and full stops.',
                'Pupils identify punctuation and rehearse two details with the sentence frames.'),
               ('Pupils plan three personal details and write three sentences; teacher offers the word bank if '
                'needed.',
                'Pupils check punctuation and take turns sharing two personal details with a partner.'),
               ('Teacher checks each pupil’s three sentences for meaning, capitals and full stops.',
                'Pupils say two personal details individually; teacher records two intelligible statements.')),
     'diff': 'Support: Rehearse using the sentence frames before writing. Extend: Add a sentence about a favourite '
             'day.'},
 2: {'pin': '25b0f56ceb017b578b8e01b35fdc701b668a06b2cac310432918eaf5e3917702',
     'prior': 'SB/WB p.58; CD2 Tracks 18–19. If audio is unavailable, read: “School on Monday, Tuesday, Wednesday, '
              'Thursday and Friday. Football match on Saturday! Hurray! Trip to the lake on Sunday! Hurray!” Lead '
              'the seven day names rhythmically for the chant.',
     'steps': (('Teacher plays Track 18 or reads the script twice, pausing at day names.',
                'Pupils point to the day names in SB p.58 and arrange seven flashcards in order.'),
               ('Teacher models “What’s your favourite day?” and leads Track 19 or the day-name chant.',
                'Pupils raise the matching card, ask and answer in pairs, then complete WB p.58 Activities 1–2.'),
               ('Teacher says seven days in mixed order and checks each pupil’s choices.',
                'Pupils identify at least five days and give one understandable favourite-day answer; teacher '
                'records both results.')),
     'diff': 'Support: Use three visible day cards first. Extend: Ask and answer the favourite-day question without '
             'a sentence frame.'},
 3: {'pin': '8dcff492fd8631a705337056fca11d6c2e801dd712e260cb5cfe09cf0d34f929',
     'prior': 'SB/WB p.59; TB p.T59; CD2 Tracks 20–22. Fallback script: Sandra: “I ride my bike on Sundays.” Pat: “I '
              'play the piano on Mondays and Fridays.” Maria: “I play football on Thursdays.” Oliver: “I ride my '
              'pony on Tuesdays and Saturdays.” Bill: “I go swimming on Wednesdays and Fridays.”',
     'steps': (('Teacher models “I go swimming on Mondays” and plays Track 20 or reads the five descriptions.',
                'Pupils match the five people with activity cards in SB p.59 Activity 1, then compare in pairs.'),
               ('Teacher models SB Activity 2 (Track 21) and a short exchange for Activity 3.',
                'Pairs ask and answer with days and activities. Use WB p.59 Activity 1 (Track 22) and Activity 2 if '
                'time allows.'),
               ('Teacher asks each pupil for three sentences and reads three short descriptions without showing the '
                'answers.',
                'Pupils say three day–activity sentences and point to three matching pictures or people; teacher '
                'records both scores.')),
     'diff': 'Support: Give day and activity cards and an “I … on …” frame. Extend: Ask a new partner a follow-up '
             'question.'},
 4: {'pin': '1e897208a709005015bfdd0cb6bcc512ea2bf6c0b897bc45fb44f328083607be',
     'prior': 'SB/WB p.60; TB p.T60. Busy week: Monday—swimming; Tuesday—play ball; Wednesday/Thursday—computer '
              'games; Friday—football; Saturday—sing; Sunday—hide-and-seek.',
     'steps': (('Teacher models scanning for a day and reading its activity in SB p.60, using Track 23 or reading '
                'aloud.',
                'Pupils underline days, circle matching activities and repeat short phrases.'),
               ('Teacher asks about Friday, Wednesday/Thursday, Saturday and Sunday; ask pupils to point to the '
                'relevant printed line.',
                'Pairs match pictures to days in SB Activity 2 and complete WB p.60 Activity 1; WB Activity 2 is an '
                'extension.'),
               ('Teacher asks individually for four printed day–activity pairs and reads three activity cues without '
                'showing the answers.',
                'Pupils point to four lines and three matching pictures; teacher records reading and listening '
                'separately.')),
     'diff': 'Support: Highlight day words in the song. Extend: Write and draw a new verse in WB p.60 Activity 2.'},
 5: {'pin': 'aefe841a10b81fddb70269c628716272b7500bbeed601a5b1fae65e3fb67c4e0',
     'prior': 'Original chant Food Days: On Monday, apples crunch and shine. / On Tuesday, noodles taste so fine. / '
              'On Wednesday, rice is on my plate. / On Thursday, bananas taste so great! Listening (do not show '
              'text): “On Monday, I eat an apple.” / “On Wednesday, I eat rice.” Supply three picture choices for '
              'each.',
     'steps': (('Teacher reads the original chant twice and models the four day–food links with pictures.',
                'Pupils point to each named food and repeat the matching day phrase.'),
               ('Teacher models “I like …” and asks which day each food appears in the chant.',
                'Pupils name three foods, state one preference and practise matching examples to pictures.'),
               ('Teacher asks each pupil to name three foods and one favourite, then reads the two unseen sentences.',
                'Pupils choose one of three pictures for each sentence; teacher records independent speech and '
                'listening separately.')),
     'diff': 'Support: Rehear the chant and use two food cards during practice. Extend: Make a new day–food line.'},
 6: {'pin': '08731cf24508d380086fd1a8a4563fd3c610de58dec4586176f6b49f1eb07a7d',
     'prior': 'Original listening clues: 1. I open my book and look at the words. 2. I wear a helmet and ride on two '
              'wheels. 3. I move my arms and legs in the pool. 4. I kick a ball with my friends. 5. I use pencils to '
              'make a picture. Key: 1 reading, 2 cycling, 3 swimming, 4 football, 5 drawing. Ask: “Do you like '
              'swimming?” / “What do you do after school?”',
     'steps': (('Teacher models how to match the first clue, then reads all five twice without naming the answers.',
                'Pupils enter clue numbers beside the shuffled activity pictures.'),
               ('Teacher rereads the clues in a different order and models the two speaking questions.',
                'Pairs explain a key word that helped them, then ask and answer both questions, swapping roles.'),
               ('Teacher reads five cues for independent matching and asks one closed and one open question.',
                'Pupils match at least four pictures and answer both questions; teacher records results '
                'separately.')),
     'diff': 'Support: Rehearse “Yes, I do / No, I don’t” and “I … after school”. Extend: Explain which word helped '
             'identify a picture.'}}


_Y2_EDITORIAL.update({7: {'pin': '65bb0b9891b53a5cb26bbf903d57b9e3da1d2bed68fc5a0f818baf37b15ed5c9',
     'steps': [['1. Teacher models “Do you like swimming?” and “What do you do after school?” with a partner, '
                'then reads two clues.',
                '2. Pupils echo the question and answer frames, then point to a picture after each clue.'],
               ['1. Teacher gives each pair four cards; partners swap roles after three questions, then hear '
                'all four clues in a shuffled order.',
                '2. Pupils use different cards to ask and answer; each gives a personal activity statement and '
                'picks the picture for each clue.'],
               ['1. Teacher monitors paired turns while others work with cards; reads three clues for an '
                'individual check without pointing.',
                '2. Each pupil completes three intelligible exchanges and identifies three pictures '
                'independently. Teacher records speaking and listening separately.']],
     'prior': 'Use reading, cycling, swimming and football cards. Cues: I kick a ball (football); I turn the '
              'pages of a book (reading); I move in the water (swimming); I ride on two wheels (cycling).',
     'diff': 'Support: Show “Yes, I do / No, I don’t” and “I … after school” frames during practice. Extend: '
             'Add a day to a personal statement.'},
 8: {'pin': '5ad058468cd53b407fb27aefae52f07216036bcd18b2a6706d30e5b311841570',
     'steps': [['1. Teacher models /eɪ/ in play, day, game and hurray; contrasts it with the vowel sound in '
                'the other four words.',
                '2. Pupils mark the shared letter a; say the first, middle and last sounds in game, then '
                'listen for /eɪ/ in the other cards.'],
               ['1. Teacher gives pairs the eight printed cards and models the difference between letter names '
                'and letter sounds using play.',
                '2. Pupils sort the cards by vowel sound, explain one choice and name the letters in play, day '
                'and game.'],
               ['1. Teacher reads six words from the check list without showing the cards; then shows play, '
                'day and game separately.',
                '2. Each pupil marks six sound choices and names the letters in three words. Record at least '
                'four accurate sound choices and all three letter-name results.']],
     'prior': 'Long a: play, day, game, hurray. Other sounds: watch, ball, what, match. Check order: play, '
              'match, day, watch, game, hurray. Key: long, other, long, other, long, long.',
     'diff': 'Support: Sort play and match first using two sound symbols. Extend: Find a familiar day word '
             'containing the same sound and name its letters.'},
 11: {'pin': '903d8c059052238f7377218074471d360a4e2a3faeabc450299769890edbec9c',
      'steps': [['1. Teacher plays Track 25 or reads the two exchanges for SB p.61 Activity 1. Use Track 26 or '
                 'model the grammar focus.',
                 '2. Pupils listen, circle the picture answers, compare in pairs and repeat the question and '
                 'both short answers.'],
                ['1. Teacher starts SB p.61 Activity 3 with four to six pupils per group: a “Yes” keeps the '
                 'direction; a “No” reverses it.',
                 '2. Pupils ask and answer using different activity cards. They then write and tick in WB p.61 '
                 'Activity 1 or follow lines in Activity 2.'],
                ['1. Teacher gives each pair new picture prompts and observes both roles without providing a '
                 'full script.',
                 '2. Each pupil asks two correctly formed weekend questions and gives two appropriate short '
                 'answers. Teacher records the two counts separately.']],
      'prior': 'SB/WB p.61; TB T61; CD2 Tracks 25–26. Model: “Do you watch TV at the weekend?” “No, I don’t.” '
               '“Do you play computer games at the weekend?” “Yes, I do.”',
      'diff': 'Support: Practise first with picture cues and the ‘Do you …?’ frame. Extend: Ask a new partner '
              'about two different activities.'}})

_Y2_EDITORIAL.update({9: {'pin': '789ee3847343e35219597f5bbb1885818cd1efbb35ea59aab0b00327c9ecc80c',
     'steps': [['1. Teacher models a written favourite-day question and reply; corrects capital letters and '
                'the full stop in the editing example.',
                '2. Pupils arrange word cards to build a day–activity sentence; then write a practice '
                'question and reply.'],
               ['1. Teacher offers picture and day-word cues, then removes the model. Show how partners can '
                'check capitals, spacing and end marks.',
                '2. Pupils draft three personal statements, swap written questions with a partner, write a '
                'reply and revise their work.'],
               ['1. Teacher checks the statements and written exchange against the two criteria; records '
                'supported and independent performance separately.',
                '2. Pupils submit their three statements, one written question and one written reply; point '
                'to one punctuation change they made.']],
     'prior': 'Frames: What is your favourite day? / My favourite day is ____. / I ____ on ____. Word bank: '
              'read a book, draw a picture, ride my bike, play football, swim. Editing example: ‘on saturday '
              'i swim’ → ‘On Saturday, I swim.’',
     'diff': 'Support: Rehearse with a question strip and one picture cue. Extend: Write a new question '
             'about a different free-time activity.',
     'objectives': 'Pupils draft and revise three statements about their free time, and write a simple '
                   'question and reply about a favourite day or activity.',
     'criteria': 'Three meaningful statements, at least two correctly punctuated; one understandable written '
                 'question and one relevant written reply.',
     'reflection': '____ pupils met both criteria. ____ pupils need further practice. Follow-up: '
                   '____________________.',
     'closure': '1. Teacher: Ask pupils to share one revised sentence.\n'
                '2. Pupils: Read it to a peer and point to the capital and full stop.'},
 10: {'pin': 'a8d4b23e26a83b25dfa7ffc452987c22c06755502d7b9ca20968fc49b43bed08',
      'steps': [['1. Teacher reads the four-line chant with a steady beat, mimes each action and pauses for '
                 'the action words.',
                 '2. Pupils echo the chant, pick matching activity cards and name the actions.'],
                ['1. Teacher models “First, mime reading. Then, mime cycling.” Sets up pairs and models how '
                 'to swap speaker and performer roles.',
                 '2. Pupils choose two cards, give two connected instructions, then swap roles. Rehearse all '
                 'four lines with gestures.'],
                ['1. Teacher shows three chant-action pictures and gives each pupil a fresh pair of cards '
                 'without providing a full script.',
                 '2. Pupils name three actions and tell a partner what to mime first and next. Teacher '
                 'records naming and instruction sequence separately.']],
      'prior': 'Original chant My Happy Day: I read my book, one, two, three! / I draw a picture, look at '
               'me! / I ride my bike, round and round! / I kick a ball across the ground! Gestures: open a '
               'book, draw, steer a bike, kick.',
      'diff': 'Support: Give two picture slots marked First and Then; rehearse with a partner. Extend: '
              'Reverse the gesture order and instruct a new partner.',
      'objectives': 'Pupils name three actions from the chant and give a short sequence of two basic '
                    'instructions to a partner.',
      'criteria': 'Three chant actions named correctly; one intelligible two-step sequence of instructions.',
      'reflection': '____ pupils met both criteria. ____ pupils need further practice. Follow-up: '
                    '____________________.',
      'opening': '1. Teacher: Show two day cards, two snack pictures and four activity cards.\n'
                 '2. Pupils: Name one day and snack, then choose an activity card as a clue to the chant.'},
 13: {'pin': 'ca59268f87a8c7b9282d6704f0c3126a9bfdee84d7add2292573f77b75fd573e',
      'steps': [['1. Teacher revisits SB p.63 choices, then highlights the short u in much and fun and '
                 'models saying each sound before blending.',
                 '2. Pupils read the story-picture options, choose a fitting line, then segment and blend '
                 'much and fun with the teacher.'],
                ['1. Teacher plays Track 29 or reads the original cue; uses the six word cards and models '
                 'one audible blend. Use WB p.63 Activity 2 with Track 30 for further practice.',
                 '2. Pupils repeat the /ʌ/ sound, blend the word cards in pairs and match selected workbook '
                 'items.'],
                ['1. Teacher shuffles the word cards, offers a new order to each pupil, and reads a short-u '
                 'cue without showing the words.',
                 '2. Pupils blend and read four words and repeat or identify /ʌ/ in the spoken cue. Teacher '
                 'records reading and sound recognition separately.']],
      'prior': 'SB/WB p.63; CD2 Tracks 29–30. Word cards: much, fun, mum, mud, duck, jump. Use the SB sound '
               'sentence or read the original cue ‘A duck jumps in the mud.’',
      'diff': 'Support: Begin with the three-phoneme words fun and mud and use counters for sounds. Extend: '
              'Underline the short-u spelling in two more examples.'},
 14: {'pin': 'f200685283c32180d614205e2d9cbb596a9c85954f47ff5a3dc7014637350559',
      'steps': [['1. Teacher plays Track 31 or reads the adapted fact set twice. Shows how a one-word answer '
                 'becomes a sentence with a capital and full stop.',
                 '2. Pupils listen for names and numbers, note their choices and help correct one model '
                 'sentence.'],
                ['1. Teacher gives three answer frames and withdraws the model before the final answers. Use '
                 'selected WB p.64 items to reinforce day or activity words.',
                 '2. Pupils write three answers about Mark, then check capitals, spaces and full stops with '
                 'a partner and make their own edits.'],
                ["1. Teacher repeats three spoken details in mixed order and collects each pupil's revised "
                 'writing separately.',
                 '2. Pupils identify three details and submit three readable, punctuated answers. Teacher '
                 'records the listening and writing results separately.']],
      'prior': 'SB/WB p.64; CD2 Track 31. If audio is unavailable, read original facts using the pictured '
               'topic: Mark studies at Park School. His brother is Ben. His teacher is Mrs Green. He plays '
               'football twice a week, swims three times and plays computer games once.',
      'diff': 'Support: Use picture cues and underline the first letter on the practice model. Extend: Write '
              'a fourth full sentence using another spoken detail.'},
 15: {'pin': '640b4b1b0eade82b8cdce56a3a3f2e88f3681f2ae157bfd75e576ade8d97d867',
      'steps': [['1. Teacher points to each line while reading the rhyme; models opening a book, drawing a '
                 'star, playing and swimming.',
                 '2. Pupils echo each line with a steady beat, point to its action card and match a '
                 'gesture.'],
                ['1. Teacher separates and blends sounds in sun and clap; gives pairs four phonics cards. '
                 'Sets up a four-line performance with two chosen gestures.',
                 '2. Pupils segment and blend sun, run, clap and stop, then rehearse the complete rhyme with '
                 'a partner.'],
                ['1. Teacher presents the four printed words in mixed order and observes the rhyme in pairs, '
                 'scoring each pupil separately.',
                 '2. Pupils blend four words and perform four intelligible lines with two gestures. Teacher '
                 'notes each result and support used.']],
      'prior': 'Original rhyme My Free Time: I read a book on Monday. / I draw a star on Tuesday. / I play a '
               'game on Wednesday. / I swim and smile on Saturday. Phonics cards: sun, run, clap, stop.',
      'diff': 'Support: Use one marker per sound and silently model the gestures. Extend: Replace one '
              'familiar action word while keeping the rhyme’s rhythm.'},
 16: {'pin': '2b0736ee7f577d213a2b915a2dd987eba32e949f190f333659fa8e9631f69be9',
      'steps': [['1. Teacher reads Aina’s text once, then pauses between days on the second reading. Models '
                 'Monday with an extra demonstration card.',
                 '2. Pupils hear each remaining day and select its matching picture, keeping their own '
                 'choices before comparing.'],
                ['1. Teacher uses printed cards for read, draw, bike and swim; models letter names '
                 'separately from their sounds.',
                 '2. Pupils name each word’s letters, match the word to a picture and tell a partner one '
                 'thing Aina does on a named day.'],
                ['1. Teacher reads four selected details in a new order and shows the four word cards '
                 'without showing the script.',
                 '2. Pupils give four day–activity matches and name the letters in four words. Teacher '
                 'records listening and letter naming separately.']],
      'prior': 'Original listening text: I’m Aina. On Monday I read a book. On Tuesday I draw a cat. On '
               'Wednesday I ride my bike. On Friday I play football. On Saturday I swim. On Sunday I rest. '
               'Picture choices: read/swim; draw/football; bike/book; football/draw; swim/rest, in the order '
               'Monday–Saturday as narrated.',
      'diff': 'Support: Give two photos per oral item and a letter strip during practice. Extend: Say a new '
              'day–activity detail for a partner to match.'}})

_Y2_EDITORIAL.update({12: {'pin': '1c05002b7a8905fa40371f8a8d7461e65c66d0b2d08d54b6358e21ec6784e8e3',
      'steps': [['1. Teacher plays Track 27 or paraphrases the printed story frames without reproducing the '
                 'dialogue. Stop at the opening, the helper and the ending.',
                 '2. Pupils listen, choose the matching frames and show how the children’s situation changes '
                 'by the end.'],
                ['1. Teacher plays Track 28 for WB p.62 Activity 1. If it is unavailable, teach with the '
                 'separate tree, rabbit and lake picture cards and the original clues above.',
                 '2. Pupils select pictures before discussing one answer with a partner; complete the '
                 'selected vocabulary items in WB p.62 Activity 2.'],
                ['1. Teacher asks where the children get lost, who helps them and what happens to the rabbit '
                 'near the lake. Give the three separate picture clues in mixed order.',
                 '2. Pupils point to the woods, the helper and the rabbit’s bump, then choose three detail '
                 'pictures. Teacher records the two groups and prompts separately.']],
      'prior': 'SB pp.62–63, Track 27. Retell: Four friends get lost in the woods. A rabbit leads them to a '
               'lake. The rabbit jumps for a carrot and bumps its head; the friends check on it. WB p.62 '
               'Track 28 is separate. Optional teacher clues, not Track 28: tall with leaves (tree); long '
               'ears (rabbit); a wide area of water (lake).',
      'diff': 'Support: Replay a short section and reduce picture choices during practice. Extend: Order '
              'three frames and tell one event in your own words.',
      'objectives': 'Pupils identify three events in a short spoken picture story and match three spoken '
                    'details to the correct pictures.',
      'criteria': 'Three accurate responses about the story and three correct matches for separate spoken '
                  'details.',
      'reflection': '____ pupils met both criteria. ____ pupils need further practice. Follow-up: '
                    '____________________.'},
 17: {'pin': 'af34a516469eb1ccbd2deb7021d9bb195e47b978af16128fefdff1d36b03222c',
      'steps': [['1. Teacher models two weekend survey exchanges, marking the question form and '
                 'demonstrating rising intonation.',
                 '2. Pupils echo the question and both possible responses, then practise the two roles '
                 'without a complete script.'],
                ['1. Teacher hands out five activity cards and models writing a short question and reply on '
                 'a slip. Ask partners to swap after three oral turns.',
                 '2. Pupils choose three activities, ask and answer, then write one question on a slip and '
                 'answer the slip received from their partner.'],
                ['1. Teacher observes three prompts while pairs work, then checks each pupil’s question and '
                 'reply slips separately from the speaking task.',
                 '2. Each pupil asks and answers about three different activities; submits one personally '
                 'written question and one relevant reply.']],
      'prior': 'Weekend prompt cards: watch TV, ride a bike, play football, read a book, go swimming. Ask '
               '‘Do you ride a bike at the weekend?’; answer ‘Yes, I do’ or ‘No, I don’t’, then add one '
               'activity.',
      'diff': 'Support: Provide activity pictures and ‘Do you …?’ as a practice strip. Extend: Ask one '
              'follow-up about the day and report the answer.',
      'objectives': 'Pupils ask and answer three simple questions about weekend activities and exchange a '
                    'written personal question and reply.',
      'criteria': 'Three intelligible oral exchanges using different activities; one clear written question '
                  'and one relevant written reply.',
      'reflection': '____ pupils met both criteria. ____ pupils need further practice. Follow-up: '
                    '____________________.'},
 18: {'pin': 'fd8b03e85ae6a18dad03e630042aa4462c629c9c4665d1c211090a22c35e388e',
      'steps': [['1. Teacher models rereading the Monday sentence to answer who is with Hana; shows how '
                 'leaving out storybook still lets the reader find the person.',
                 '2. Pupils reread that line, underline ‘with her sister’, and point to the words that '
                 'answer who.'],
                ['1. Teacher gives pairs Wednesday, Friday, Saturday and Sunday cards. Model skimming past '
                 'bicycle if the question asks where.',
                 '2. Pupils match four days to four events and reread the sentence that supports each match; '
                 'each partner explains one reading choice.'],
                ['1. Teacher gives pupils a fresh copy and asks where Hana cycles and why she likes Sunday; '
                 'observe their reading strategy, not spelling.',
                 '2. Pupils mark four day–activity details, give two supported answers and show one line '
                 'they reread or one nonessential word they skipped.']],
      'prior': 'Original text, Hana’s Busy Week: On Monday, Hana reads a storybook with her sister. On '
               'Wednesday, she rides her bicycle in the park. On Friday, she plays football with her '
               'friends. On Saturday, she helps her mother in the garden. On Sunday, she draws at home. She '
               'likes Sunday because she loves drawing.',
      'diff': 'Support: Use a day strip to locate a line and reread it together during practice. Extend: '
              'Write a new detail question and indicate the answer line.',
      'objectives': 'Pupils locate four stated details and answer two questions by rereading or skipping a '
                    'word they do not need.',
      'criteria': 'Four correct day–activity details; two text-supported answers, with evidence of rereading '
                  'or skipping a nonessential word.',
      'reflection': '____ pupils met both criteria. ____ pupils need further practice. Follow-up: '
                    '____________________.'}})

_Y2_EDITORIAL.update({19: {'pin': '4eead312efcc1dd4a34296b0967b7f94dc61addd18d57f4186cb91f399ed98d3',
      'steps': [['1. Teacher models two day–activity sentences and combines two activity phrases with and. '
                 'Demonstrates correcting a lower-case day and a missing full stop.',
                 '2. Pupils choose a day card, rehearse a sentence, then show where to place the capital, '
                 'spaces and full stop.'],
                ['1. Teacher gives four day cards and a check list: capitals, spacing, meaning, full stops, '
                 'and a correct use of and. Shows one way to revise a draft.',
                 '2. Pupils draft four sentences with one joined pair, reread their text and mark two '
                 'checks or changes.'],
                ['1. Teacher compares first and final versions. Record meaning, correct punctuation, the '
                 'joined pair and two explained checks separately.',
                 '2. Pupils submit both versions and show two improvements or explain two checks if the '
                 'original was already correct.']],
      'prior': 'Use day cards Monday, Wednesday, Saturday and Sunday. Activity word bank: read a book; ride '
               'my bike; play football; draw pictures; go swimming; watch TV. Model joining two action '
               'phrases with and.',
      'diff': 'Support: Provide day and action phrase cards to arrange before writing. Extend: Add a second '
              'pair joined by and without a printed frame.'},
 20: {'pin': '229e35b2973ac85c1a0271cc84adb5637bb4f6de77400d5b933992b68eecdf89',
      'steps': [['1. Teacher shows the four activities, models line rhythm and points to an action word '
                 'before demonstrating its gesture.',
                 '2. Pupils echo all four lines and choose two gestures that match the words.'],
                ['1. Teacher gives groups time to rehearse and models a simple written question such as '
                 '‘What do you do on Saturday?’.',
                 '2. Pairs perform the chant, then write and swap one question slip each and answer the '
                 'slip they receive.'],
                ['1. Teacher observes each pupil in a paired performance, then checks the two writing roles '
                 'from their separate slips.',
                 '2. Pupils perform four lines with two gestures, submit their own question and their '
                 'reply. Teacher scores performance and written meaning separately.']],
      'prior': 'SB p.65 is the poem reference. Original class chant: Read a book, turn a page! / Ride a '
               'bike, off we go! / Kick a ball, run and play! / Draw a picture, show a friend! Use matching '
               'mime gestures.',
      'diff': 'Support: Prompt with the action pictures and a practice question strip. Extend: Change one '
              'action word without losing the rhythm.',
      'objectives': 'Pupils perform four lines with gestures and exchange a simple written question and '
                    'reply about their leisure activities.',
      'criteria': 'Four intelligible lines and two matching gestures; one understandable written question '
                  'and one relevant written reply.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 21: {'pin': '8f3f495f6329990a583381c53197abb9cf09a7925161ff977f3cdf4f53031679',
      'steps': [['1. Teacher lets pupils read the SB p.66 panel, reads it aloud or plays Track 33, then '
                 'models locating one idea in a printed line.',
                 '2. Pupils reread and point to three sentences or phrases about healthy habits.'],
                ['1. Teacher models asking about a partner’s routine and demonstrates one picture sort '
                 'using a reason from the panel.',
                 '2. Pupils ask a partner two simple routine questions, compare one answer and sort the six '
                 'pictures using evidence.'],
                ['1. Teacher asks each pupil to locate three ideas and listens while both partners ask a '
                 'fresh question before checking the six picture choices.',
                 '2. Pupils point to three printed ideas and ask two distinct questions. Teacher records '
                 'text evidence, question clarity and sorting separately.']],
      'prior': 'SB p.66, optional WB p.66, CD2 Track 33 if available. Use the health panel and six pictured '
               'activities. Focus on habits, not body size or moral labels.',
      'diff': 'Support: Highlight the opening words of a line and provide oral question stems during '
              'practice. Extend: Explain one picture choice using a phrase from the panel.',
      'objectives': 'Pupils locate three healthy-life ideas and ask two simple questions to learn about a '
                    'partner’s habits.',
      'criteria': 'Three ideas located in the text and two intelligible questions asked. At least five of '
                  'six picture choices accurately classified in follow-up.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 22: {'pin': '74a0cd47650c59a6edb18f6c58ed4ab6bc8039e1a69e8c814622b0f5306016a8',
      'steps': [['1. Teacher demonstrates an hours question, responds with a personal number, and models '
                 'one mark in the correct survey cell.',
                 '2. Pupils rehearse asking and answering, then choose the right cell for a model number.'],
                ['1. Teacher forms groups of four, assigns three activity prompts, then shows how tally '
                 'marks form a simple bar chart.',
                 '2. Each pupil asks about three activities, gives their own answers, rotates roles and '
                 'charts one survey result.'],
                ['1. Teacher listens to three exchanges per pupil in small-group rotations and compares one '
                 'reported result with the pupil’s tally.',
                 '2. Pupils ask and answer about three activities and report one accurate finding. Teacher '
                 'records questions, answers and report separately.']],
      'prior': 'SB p.67 survey; optional number reading WB p.67. Model: ‘How many hours a week do you read '
               'books?’ Categories: sport, TV, play with friends, reading, computer games. Tally bands: '
               '1–2, 3–4, 5–6, 7+; note 0 if needed.',
      'diff': 'Support: Use cards with icons and the four number bands. Extend: Compare two survey bars in '
              'one spoken sentence.'},
 23: {'pin': '8f2fcd3215ec3c55c9f41bcfa7bd8e67cb728a540f0f59d8c4fcf4cfb07b0d83',
      'steps': [['1. Teacher introduces four key actions with pictures; plays Track 34 or narrates and '
                 'mimes the six actions in order.',
                 '2. Pupils respond to the spoken story with mime and select a matching picture when '
                 'asked.'],
                ['1. Teacher directs pupils to order the six SB p.68 pictures, then prompts pairs to check '
                 'sentence order and give a partner one classroom instruction.',
                 '2. Pupils number their own picture sequence before comparing, then take turns giving and '
                 'following two instructions.'],
                ['1. Teacher says four short classroom instructions in a new order without first modelling '
                 'the actions; checks the six-picture story separately.',
                 '2. Pupils respond to four commands and submit the ordered pictures. Teacher records '
                 'independent action versus use of gesture support.']],
      'prior': 'SB p.68, CD2 Track 34 if available. Teacher-created retelling, not an audio transcript: sit '
               'at a piano, pretend to play, block your ears, open the lid, look inside, bring the cat '
               'down. Use pictures and safe mime only.',
      'diff': 'Support: Pair each rehearsal command with one clear picture and repeat it once. Extend: Give '
              'a partner a two-action sequence.'},
 24: {'pin': 'f80a9242dc88a12853e889f731d14d98f139376e44c28e18697c7f189c7ee7fb',
      'steps': [['1. Teacher models how to find an illustrated entry by heading and picture. Shows one '
                 'poster entry with a day, capital and full stop.',
                 '2. Pupils find four words, note where each was found, group them as activities or objects '
                 'and plan four entries.'],
                ['1. Teacher checks the lookup list, then organises a paired poster walk. Models asking '
                 'what day matches an activity.',
                 '2. Pupils write four entries on a poster, add simple visual cues, then find two answers '
                 'from a classmate’s written poster.'],
                ['1. Teacher checks the four entries and asks pupils to show one dictionary lookup; checks '
                 'the four grouped words and two poster answers.',
                 '2. Pupils present the poster and the independent lookup list; point to the lines '
                 'supporting their two answers.']],
      'prior': 'SB p.69 poster; optional WB p.69 review. Use a real picture dictionary or teacher-developed '
               'mini-dictionary with pictures and an index. Example: Monday, I read a book. Sort chosen '
               'words as activities or objects.',
      'diff': 'Support: Use a mini-dictionary with tabs and a rehearsal sentence frame. Extend: Add two '
              'topic words in a third category they can explain.',
      'objectives': 'Pupils write four punctuated day–activity entries and use a picture dictionary to '
                    'find, list and group four words.',
      'criteria': 'Four meaningful entries with capitals and full stops; four dictionary words located, '
                  'listed and grouped, with two answers supported by a classmate’s poster.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'}})

_Y2_EDITORIAL.update({25: {'pin': '96db8c9accdf2d66a28cbcf283a9f2db51b5dc1ca995aa3633f905e46a9dffae',
      'steps': [['1. Teacher names the four activities, reads the original rhyme twice and models opening a '
                 'book with two hands for the first line.',
                 '2. Pupils choose a gesture for each line and rehearse without needing to recite the words.'],
                ['1. Teacher rereads the rhyme with natural rhythm, varying which pupil leads the gesture and '
                 'giving time to choose.',
                 '2. Pupils respond by mime or picture choice. Partners swap leader and follower, then try a '
                 'new gesture for one line.'],
                ['1. Teacher reads the full prompts ‘On Tuesday, I draw a tree’ and ‘On Sunday, I go '
                 'swimming’, with activity pictures but no written prompts.',
                 '2. Pupils show three independent rhyme responses and select the main idea of both sentences. '
                 'Teacher records the two results separately.']],
      'prior': 'Original teaching rhyme, Free-Time Days: Monday, Monday, read with me. / Tuesday, Tuesday, '
               'draw a tree. / Saturday, Saturday, ride my bike. / Sunday, Sunday, swim with me! Use book, '
               'tree, bicycle and swimming pictures.',
      'diff': 'Support: Rehearse with two picture choices, then offer four during the rhyme. Extend: Create a '
              'different gesture for one line and show it to the group.',
      'materials': 'Board, teacher-created rhyme and four pictures: book, tree, bicycle and swimming.'},
 26: {'pin': '55c163321c5831ae93180a476e2fe00a24298c0ed0963390abc730afb275c817',
      'steps': [['1. Teacher points to the eight places in the SB p.70 picture and plays Track 35 or names the '
                 'places. Use Track 36 for chant rehearsal, if available.',
                 '2. Pupils point and repeat, then listen to the whole example ‘The family eats here’ and '
                 'select the dining room.'],
                ['1. Teacher reads original clue sentences for the remaining places, using the picture, not '
                 'displaying the words. Model a label and cover it before pupils write.',
                 '2. Pupils select the places from spoken clues, compare choices in pairs, then label four '
                 'chosen locations using the rehearsed spelling.'],
                ['1. Teacher reads the eight clue phrases as whole sentences, in mixed order, using the room '
                 'picture. Keep a separate spelling check.',
                 '2. Pupils point or mark one answer per clue and submit four labels. Teacher records which '
                 'choices or spellings needed a prompt.']],
      'prior': 'Super Minds 1 SB p.70 / TB T70; WB p.70 optional. CD2 Track 35 presents the eight home words; '
               'Track 36 is the chant. Labels: bathroom, bedroom, living room, hall, dining room, kitchen, '
               'stairs, cellar. Original clue key: take a bath (bathroom); go to sleep (bedroom); sit on a '
               'sofa (living room); come in the front door (hall); eat dinner (dining room); cook (kitchen); '
               'go up the steps (stairs); go below the house (cellar).',
      'diff': 'Support: Reread a whole clue and offer two pictures in rehearsal. Extend: Give a peer a new '
              'spoken detail without saying the name of the room.',
      'objectives': 'Pupils identify at least six of eight specific details in simple spoken sentences with '
                    'picture support and spell four familiar room words in guided writing.',
      'criteria': 'Six correct room or place choices from eight spoken clues; four room words correctly '
                  'spelled in guided labels.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 27: {'pin': 'd5c997356a0a60e1b880ba6a25e7c7addb3ff2b604edccbea6e45f8f45264e79',
      'steps': [['1. Teacher uses three picture cards to model the sequence and contrasts an instruction with '
                 'a question about a habit.',
                 '2. Pupils arrange three cards and practise giving the sequence with first, next and '
                 'finally.'],
                ['1. Teacher assigns a speaker and a listener; after the cards are reordered, asks a supported '
                 'question about a free-time habit.',
                 '2. Each pupil gives a fresh three-step sequence and listens to a partner’s sequence before '
                 'swapping. Pupils answer a practice question.'],
                ['1. Teacher hears an individual three-step sequence. Ask three short questions, supported by '
                 'pictures: ‘Do you play outside?’, ‘Do you eat fruit?’ and ‘What do you do on Saturday?’',
                 '2. Pupils speak their sequence and respond to the three questions. Teacher records order, '
                 'clarity and listening answers separately.']],
      'prior': 'Original lesson cards: eat fruit, drink water, read a book, play outside, draw, ride a bike. '
               'Model ‘First, eat fruit. Next, play outside. Finally, drink water.’',
      'diff': 'Support: Offer three ordered symbols and one practice stem. Extend: Give the listener a '
              'four-step sequence without showing the order first.',
      'materials': 'Six action cards for the original model, picture prompts and the whiteboard.'},
 28: {'pin': '2ccd130765e9b9a93d702a95b25fa0e7db6ee6c36f620b6c45fd2e5092be09c8',
      'steps': [['1. Teacher displays the short text, models finding an answer to ‘Who plays with Adam?’ and '
                 'underlines the words that support it.',
                 '2. Pupils locate one other detail and show the phrase they used, then compare which clue '
                 'words helped.'],
                ['1. Teacher turns a sentence about an activity into the instruction ‘Read a book’. Provides a '
                 'verb bank and asks pupils to give their partner a new task.',
                 '2. Pupils choose two actions from the text and write two clear instructions for a classmate, '
                 'using an action verb at the start.'],
                ['1. Teacher asks independently: ‘Where does Adam play football?’, ‘What does Sara do under a '
                 'tree?’ and ‘What does Adam do after lunch?’',
                 '2. Pupils mark the source phrases for their three answers and submit two instructions. '
                 'Teacher checks details and written instruction meanings separately.']],
      'prior': 'Original short text, Our Saturday: Adam plays football in the park with his brother. Sara '
               'reads under a tree. After lunch, Adam rides his bike and Sara draws a cat. In the evening, the '
               'family watches TV.',
      'diff': 'Support: Highlight Adam, Sara and after lunch before rereading. Extend: Write a fresh question '
              'whose answer is stated in the text.',
      'materials': 'Teacher-created Our Saturday text, board, pencils and exercise books.'},
 29: {'pin': '99b69a92bc684951ef40407131ed82f3635a03231499f015ef125d52f0f792c4',
      'steps': [['1. Teacher demonstrates correcting a day name, I and an end stop, then makes one spelling '
                 'correction using the word bank.',
                 '2. Pupils identify the changes and practise writing a different sentence with the book '
                 'closed.'],
                ['1. Teacher models look, cover, write, check with one word and gives three action prompts '
                 'with the sentence frames.',
                 '2. Pupils practise five target words, draft three different sentences and use a checklist to '
                 'revise capitals, spaces and full stops.'],
                ['1. Teacher covers the bank; gives guided prompts: __ a book; __ football; ride a __; __ a '
                 'picture; I can __. Checks the three completed sentences separately.',
                 '2. Pupils supply read, play, bike, draw and swim in the guided phrases and submit their '
                 'revised sentences. Teacher records spelling and punctuation separately.']],
      'prior': 'Original word bank: read, play, bike, draw, swim. Frames: After school, I ____. On Saturday, I '
               '____. On Sunday, I ____. Model: ‘on sunday i ride my bike’ → ‘On Sunday, I ride my bike.’',
      'diff': 'Support: Use picture cues and a sentence frame during rehearsal. Extend: Add a fourth sentence '
              'and explain a correction to a partner.',
      'materials': 'Board, exercise books, word bank and a capitals/spaces/full-stop checklist.',
      'objectives': 'Pupils spell at least four of five familiar words in guided writing and use appropriate '
                    'capitals and full stops in at least two of three sentences.',
      'criteria': 'At least four of five target words are correctly spelled; at least two of three meaningful '
                  'sentences use appropriate capitals and full stops.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 30: {'pin': 'f679d0ec089d860efdb0baf0e38980e2e37eafca13d86b6221bd3d1485e41130',
      'steps': [['1. Teacher performs the model chant and demonstrates asking a partner to listen or help '
                 'choose an action word.',
                 '2. Pupils tap the rhythm, choose two activities and practise one polite way to get attention '
                 'or ask for help.'],
                ['1. Teacher offers two stems: ‘I ___ when school is done. / I ___ and have some fun.’ Gives a '
                 'real reason to ask for a word or a listening partner.',
                 '2. Pupils make two original lines and ask for attention or help at the point they need it, '
                 'then rehearse with a partner.'],
                ['1. Teacher hears each pupil’s two lines, then provides a fresh short scenario where the '
                 'pupil needs a classmate’s attention or a word cue.',
                 '2. Pupils perform their chant and make an intelligible request. Teacher records chant '
                 'content and suitability of the request separately.']],
      'prior': 'Original model chant, After School: ‘I read my book when school is done. / I play with friends '
               'and have some fun.’ Action words: read, draw, swim, play, ride. Help frames: ‘Excuse me, can '
               'you help me think of a word?’ / ‘Could you listen to my line, please?’',
      'diff': 'Support: Offer a choice of two action cards and a spoken request starter. Extend: Change the '
              'chant beat or request help without a provided stem.',
      'materials': 'Board, five action-word cards, original chant and help request frames.',
      'objectives': 'Pupils make and perform a two-line free-time chant and use an appropriate statement or '
                    'question to ask someone for attention or help.',
      'criteria': 'Two meaningful chant lines using at least two activity words, one intelligible performance '
                  'and one suitable spoken request for attention or help.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'}})

_Y2_EDITORIAL.update({31: {'pin': 'c78babef7d9eaacf790aa48b86569e8f85011f64745ce96e760e91a04eae32b5',
      'steps': [['1. Teacher contrasts one item and two items on Plan A and models ‘There’s a bed’ and ‘There '
                 'are two chairs’ with two pictures.',
                 '2. Pupils choose the matching room card and rehearse one singular and one plural '
                 'description.'],
                ['1. Teacher gives partners different plans and models ‘What’s in the kitchen?’ without '
                 'showing the other plan.',
                 '2. Each pupil describes three pictured objects or groups of objects; the listener points to '
                 'the room and checks the revealed plan.'],
                ['1. Teacher uses Plan B and reads ‘There are two chairs here’, ‘There is a bed and a lamp '
                 'here’ and ‘There are two sofas here’. Listen to three descriptions from each pupil '
                 'separately.',
                 '2. Pupils point to kitchen, bedroom and living room in response and describe three objects '
                 'without a spoken model. Teacher records speaking and listening separately.']],
      'prior': 'Super Minds 1 SB p.71 reference. Original Plan A: bedroom–one bed; kitchen–one table; living '
               'room–one sofa; bathroom–one bath. Plan B: bedroom–one bed and one lamp; kitchen–two chairs; '
               'living room–two sofas; bathroom–one bath.',
      'diff': 'Support: Offer room pictures and singular/plural frames in rehearsal. Extend: Describe a room '
              'with two details without naming it.'},
 32: {'pin': '308c53574415f8ccb4810fc158898543775aac3efa93c48396c1e5759be3c155',
      'steps': [['1. Teacher reads Lily’s script with picture support. Models nodding or pointing to '
                 'acknowledge a partner, then letting the partner continue.',
                 '2. Pupils listen without the written text and practise responding by gesture to a room '
                 'clue.'],
                ['1. Teacher pairs pupils and shows how to extend a two-turn clue exchange: speaker gives a '
                 'clue, listener points, speaker adds one detail.',
                 '2. Each pupil uses a non-verbal response in two exchanges and listens for the follow-up '
                 'detail before swapping roles.'],
                ['1. Teacher rereads the script and asks four questions: Which room is big? What colour is the '
                 'sofa? How many chairs are in the kitchen? Where is Lily’s bedroom?',
                 '2. Pupils select living room, blue, two and upstairs from pictures or options. Teacher '
                 'records detail choices and both meaningful responses separately.']],
      'prior': 'Super Minds 1 SB p.73 topic reference. Original listening text: My name is Lily. My old house '
               'has a small kitchen and a big living room. There is a blue sofa in the living room. There are '
               'two chairs in the kitchen. My bedroom is upstairs. I read books there.',
      'diff': 'Support: Replay just the whole sentence and use two pictures in practice. Extend: Add a detail '
              'and wait for a partner’s non-verbal reply.',
      'materials': 'Board, the original listening script, room/object pictures and upstairs/downstairs '
                   'arrows.'},
 33: {'pin': 'bde384be95a9325563ac6cf9966a749b7182dd54f5c6f18c91180eb4f0f88783',
      'steps': [['1. Teacher shows how to reread ‘In the kitchen there is a red cup’ and locate the words that '
                 'make the meaning clear.',
                 '2. Pupils mark a useful word or phrase and reread the line rather than relying on the '
                 'picture alone.'],
                ['1. Teacher models passing over ‘creaky’ to keep the general idea, and asks pupils to reread '
                 'the next line without translating the adjective.',
                 '2. Pupils reread a second line, demonstrate passing over one nonessential word and explain '
                 'or show what happened.'],
                ['1. Teacher observes individual rereading and asks what jumped out. Then says two separate '
                 'short sentences: ‘The children hear a sound upstairs’ and ‘They take the cat to the living '
                 'room’.',
                 '2. Pupils show the text evidence and select the big idea from two picture pairs. Teacher '
                 'records the reading strategies and the two listening choices separately.']],
      'prior': 'Super Minds 1 SB pp.74–75 topic reference. Original text, A Surprise Upstairs: Ben and Mia '
               'visit an old house. In the kitchen there is a red cup. Upstairs they hear a strange sound near '
               'a creaky cupboard. A little cat jumps out. They take the cat to the living room.',
      'diff': 'Support: Reveal one sentence at a time and leave one key clue visible. Extend: Explain why an '
              'unknown adjective does not stop you understanding the event.',
      'materials': 'Printed original text, room and cat pictures, board and two listening-choice strips.'},
 34: {'pin': '0e5243fdd8cda651357fc5fbbee16bffb748ad112921e91b30eb11ea954be6fa',
      'steps': [['1. Teacher models look, cover, write and check with ‘bedroom’, then uses it in a familiar '
                 'frame.',
                 '2. Pupils rehearse the seven words and complete two room labels using visual prompts.'],
                ['1. Teacher models personal questions ‘Where do you read at home?’ and ‘What is in your '
                 'favourite room?’ Pupils may answer for an imaginary home.',
                 '2. Each pupil asks two questions of a partner, listens to the answers and adds one sentence '
                 'or label to their own plan.'],
                ['1. Teacher covers the word bank and gives seven picture-guided gaps in phrases or labels. '
                 'Listens for two genuine questions rather than answers to questions.',
                 '2. Pupils submit the seven entries and ask both questions. Teacher records five-or-more '
                 'spellings and two intelligible personal questions separately.']],
      'prior': 'Original plan: bedroom–bed; kitchen–table; living room–sofa; bathroom–bath; hall–door. Seven '
               'spellings: bedroom, kitchen, bathroom, bed, table, sofa, hall. Frame: There is a ___ in the '
               '___.',
      'diff': 'Support: Give the room picture and one first-letter cue in practice. Extend: Add a new guided '
              'sentence and ask one unprompted follow-up.',
      'materials': 'Board, exercise books, seven word cards and an original house plan.'},
 35: {'pin': '299ae553c05fb6df18bff5efd6c1b56512402bae1f7237b7228a7efcbab0d7d4',
      'steps': [['1. Teacher says the four lines, models rhythm and adds one clear gesture for each room. '
                 'Pairs picture cues with spoken lines.',
                 '2. Pupils echo the four lines with a steady beat and choose two gestures that help show '
                 'their meaning.'],
                ['1. Teacher asks a partner to say ‘I’m in this room’ while stirring or miming washing. Uses '
                 'two different room choices for practice.',
                 '2. Pupils rehearse their rhyme, interpret two short spoken messages using the speaker’s cue, '
                 'then swap roles.'],
                ['1. Teacher hears each pupil say four lines; gives two spoken messages with visual cues but '
                 'without naming the rooms.',
                 '2. Pupils perform with two meaningful gestures and choose the two room pictures. Teacher '
                 'records pronunciation/rhythm and clue-based understanding separately.']],
      'prior': 'Super Minds 1 SB p.72 topic reference. Original rhyme, Inside My House: In the kitchen, stir '
               'and bake. / In the bedroom, rest and wake. / In the living room, sit and play. / In the '
               'bathroom, wash each day.',
      'diff': 'Support: Give a line-by-line picture strip. Extend: Substitute one action and present the '
              'altered line with a gesture that makes sense.',
      'materials': 'Four room pictures, original rhyme and board. Use gestures while speaking, not as a silent '
                   'mime test.'},
 36: {'pin': '11e4c0eb2e1265b0794aaa6a0f94016cbe62dc0daa3d385d2bb06cf87dc11156',
      'steps': [['1. Teacher introduces four room cards, then tells Mia’s story with pictures but without '
                 'giving the order away.',
                 '2. Pupils listen for where Mia goes and pick up a room card when a detail makes it '
                 'recognisable.'],
                ['1. Teacher retells the story and models how first, next and finally signal order without '
                 'revealing the correct arrangement.',
                 '2. Pupils put three picture events in order then briefly compare one choice with a partner; '
                 'each pupil keeps their own sequence.'],
                ['1. Teacher reads four separate details in mixed order: ‘Two chairs are here’, ‘There is a '
                 'small bed here’, ‘There are two sofas here’ and ‘You can see a bath here’.',
                 '2. Pupils submit kitchen–bedroom–living room in order and match all four independent clues. '
                 'Teacher records story sequence and details separately.']],
      'prior': 'Original spoken story: Mia visits an old house. First, she sees two chairs in the kitchen. '
               'Next, she goes upstairs to a bedroom with a small bed. Finally, she goes downstairs to the '
               'living room and sees two sofas. Extra detail card: bathroom–bath.',
      'diff': 'Support: Replay one whole sentence and offer a visual first/next/finally strip. Extend: Retell '
              'one event using its room and object.',
      'materials': 'Three story-event cards, four room picture cards and original teacher-read text.'}})

_Y2_EDITORIAL.update({37: {'pin': '8033f2c4a4b45a54d779ffae3fe850694103cdb9eddbb9621893b6c1482dde2d',
      'steps': [['1. Teacher models a personal question and an object description, contrasting ‘a blue sofa’ '
                 'with ‘two small chairs’.',
                 '2. Pupils practise taking turns, then describe two objects from their own or an imaginary '
                 'home.'],
                ['1. Teacher gives each pupil a different room card and requires three independent questions '
                 'before revealing the partner’s card.',
                 '2. Pupils ask what their partner has or likes, mark three answers and describe two items '
                 'without reading a complete model.'],
                ['1. Teacher observes each pupil asking three different questions and describes the checklist: '
                 'clear question, suitable object word and detail.',
                 '2. Pupils exchange three questions and each describe two objects. Teacher records '
                 'intelligible questions and descriptions separately.']],
      'prior': 'Original room cards: kitchen–table or two chairs; bedroom–bed or two beds; living room–sofa or '
               'two sofas. Models: Is there a table in your kitchen? What’s in your favourite room? My sofa is '
               'blue.',
      'diff': 'Support: Use question stems and room pictures. Extend: Ask a follow-up about colour or number.',
      'materials': 'Two original house plans, object pictures and oral question cue cards.'},
 38: {'pin': '45e040e2de765d04a1a30d10acbb937dbf08537614f6af65f45ef13094e58eac',
      'steps': [['1. Teacher names a bed, stretches its sounds and moves one counter per sound. Contrasts '
                 'sounds with letter names.',
                 '2. Pupils listen, reproduce the three sounds and move the counters as they segment bed and '
                 'cat.'],
                ['1. Teacher models holding each first consonant apart in stop and clap. Gives a sound strip '
                 'without letters for a listening rehearsal.',
                 '2. Pupils tap four separate sounds in the two longer words, then sort the four target words '
                 'by sound count.'],
                ['1. Teacher says four target phonemes for repetition, then presents the four printed words in '
                 'a new order and points to empty sound boxes.',
                 '2. Pupils repeat each sound, then say the individual phonemes in all four words. Teacher '
                 'records recognition/reproduction and segmenting separately.']],
      'prior': 'Original phoneme cards: bed /b/ /e/ /d/; cat /k/ /æ/ /t/; stop /s/ /t/ /ɒ/ /p/; clap /k/ /l/ '
               '/æ/ /p/. Use three or four movable counters; do not say letter names.',
      'diff': 'Support: Use pictures and show one counter at a time. Extend: Segment a new familiar word such '
              'as step.',
      'materials': 'Four picture/word cards, counters and three- or four-box sound strips.'},
 39: {'pin': '85bd6bc035f69ef4a196d8d2ed5828ae7e144c3f437b514a535955b8f2e837cd',
      'steps': [['1. Teacher shows a room/object/number plan and turns one row into a meaningful sentence, '
                 'pointing out its capital and final stop.',
                 '2. Pupils choose three different rooms or locations and complete all three planning rows '
                 'with objects.'],
                ['1. Teacher models comparing a draft with its plan and repairing a missing detail or end '
                 'stop.',
                 '2. Pupils draft three sentences; reread them against their own plans, then mark at least one '
                 'edit or an explained check.'],
                ['1. Teacher collects plan, draft and final version; checks three matching ideas and '
                 'appropriate capitals/stops in at least two sentences.',
                 '2. Pupils submit the three versions and point to one specific correction or a check that '
                 'kept an already-correct sentence.']],
      'prior': 'Original planning grid: room | object | number for three rows. Models: There is a table in the '
               'kitchen. There are two chairs in the dining room. My bedroom has a bed.',
      'diff': 'Support: Offer movable picture cues and one starter. Extend: Add number or colour and explain '
              'the change.',
      'materials': 'Three-row room/object planning grid, pictures, exercise books and proofreading strip.'},
 40: {'pin': '19995a3c39c304d70754d9227eefe3ecd5547e4daf763c3d6f913912b8402198',
      'steps': [['1. Teacher taps a steady beat while saying the model and shows how replacing one room and '
                 'action changes meaning.',
                 '2. Pupils echo the chant, then choose two room/action combinations for their own lines.'],
                ['1. Teacher gives a partner rehearsal structure and makes two picture choices available for a '
                 'separate listening activity.',
                 '2. Pupils compose two lines, rehearse and perform with a beat. Partners identify the main '
                 'action of a spoken practice line.'],
                ['1. Teacher reads ‘In this unusual house, the children play in the kitchen’ and ‘The family '
                 'sleeps in the big room’. Ask what the sentences are mainly about.',
                 '2. Pupils perform two meaningful chant lines and choose pictures for the two main ideas. '
                 'Teacher records each skill separately.']],
      'prior': 'Original chant: ‘In my bedroom, I can sleep. / In the kitchen, I can eat. / In the living '
               'room, I can play. / In my house, I like to stay.’ Frame: In the ___, I can ___.',
      'diff': 'Support: Provide a picture sequence and a spoken frame. Extend: Make a new line that still fits '
              'the beat.',
      'materials': 'Original chant, room and action cards, board and two picture choice strips.'},
 41: {'pin': '82b5ed6461875049bf3e5240e5e6b4f15a2c4dc06e3860f5d94cf81a2d41697a',
      'steps': [['1. Teacher models /ʃ/ without adding a vowel, contrasts ship and shop, and shows sh '
                 'occupying one sound box.',
                 '2. Pupils listen, point to the named picture, then repeat /ʃ/ and the word.'],
                ['1. Teacher slides a finger under sh–i–p and models joining three sounds smoothly. Shows fish '
                 'with sh at the end.',
                 '2. Pupils blend all four printed words aloud and place each matching picture above its '
                 'word.'],
                ['1. Teacher shuffles four printed cards, asks each pupil to identify and say /ʃ/ in a spoken '
                 'example, then listens for their independent blending.',
                 '2. Pupils say /ʃ/ and blend the words without copying a previous answer. Teacher records '
                 'both counts and the prompt level.']],
      'prior': 'Super Minds 1 SB p.75 topic reference. Original phonics alternative, not a textbook '
               'transcript: ship, shop, fish, dish. sh represents one /ʃ/ sound at the beginning or end.',
      'diff': 'Support: Use three sound boxes and tap the sh box once. Extend: Identify whether /ʃ/ starts or '
              'ends one fresh word.',
      'materials': 'Four picture/word cards, three-box sound strip, teacher-made ship/shop/fish/dish prompts.',
      'objectives': 'With support, pupils recognise and reproduce /ʃ/ in familiar words and blend the phonemes '
                    'in four printed sh words.',
      'criteria': 'Produce /ʃ/ accurately in at least three of four words and blend at least three of four '
                  'printed words; note support.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 42: {'pin': 'd36c6e80266377b424b04738492ac211a3de46ae6f04f93dd0ff0ff2e2fd72f0',
      'steps': [['1. Teacher uses the short original text and contrasts its main message with one detail about '
                 'the kitchen.',
                 '2. Pupils reread and choose a picture showing what the whole passage is about.'],
                ['1. Teacher models beginning /b/, middle /e/ and final /d/ in bed. Shows how to touch the '
                 'three positions while sounding out.',
                 '2. Pupils use pictures or printed words to sound out first, middle and last in cup, mat and '
                 'rug; compare positions with a partner.'],
                ['1. Teacher offers three gist choices and asks pupils to point to a phrase supporting theirs, '
                 'then presents three sound words in a new order.',
                 '2. Pupils choose the main idea and say all three positions for at least three words. Teacher '
                 'notes gist and phoneme evidence separately.']],
      'prior': 'Super Minds 1 SB p.76 topic reference. Original text: ‘My house has a kitchen and a bedroom. I '
               'eat in the kitchen. I read books in my room. It is my favourite place to be.’ Position words: '
               'bed, cup, mat, rug.',
      'diff': 'Support: Use a one-sentence strip and one colour per sound position. Extend: Suggest a '
              'different short title and explain the choice.',
      'materials': 'Original passage, three gist picture strips, pictures and three-slot phoneme mats.'},
 43: {'pin': '13ee18d194cec2db6b3644774dc6c24b46be3347fa4bf28aebaee73b8aa2750e',
      'steps': [['1. Teacher writes one question and reply, then uses and to join two object words without '
                 'repeating the unchanged phrase.',
                 '2. Pupils identify the part that asks for personal information, then give two objects that '
                 'can be joined with and.'],
                ['1. Teacher gives pupils two slips and allows replies about their own or an imaginary room. '
                 'Models checking that the answer matches the question.',
                 '2. Pupils write two questions, exchange slips and write two relevant replies, each joining '
                 'two words or phrases with and.'],
                ['1. Teacher collects each pupil’s two questions and two replies. Checks that both answers are '
                 'relevant and that and links two sensible parts.',
                 '2. Pupils submit the four pieces of writing and underline what and joins. Teacher checks the '
                 'two communication roles and both links.']],
      'prior': 'Super Minds 1 SB p.77 topic reference. Original models: ‘What is in your room?’ ‘There is a '
               'bed and a lamp.’ ‘What do you keep near your bed?’ ‘I keep a book and a toy.’',
      'diff': 'Support: Offer a question stem and two object cards. Extend: Ask a new question with no written '
              'stem.',
      'materials': 'Two question slips per pupil, reply cards, room pictures and exercise books.',
      'closure': '1. Teacher: Show an anonymous correct question and underline one pair joined by and.\n'
                 '2. Pupils: Read one question or say which two words and joins.'},
 44: {'pin': '745ab68ee2e6b589405460863a738a103ddc0e4ae9d1f46dc5217f17307bcb5a',
      'steps': [['1. Teacher shows the four habitats and models describing a feature, for example ‘The sand is '
                 'dry’. Models politely getting a partner’s attention.',
                 '2. Pupils choose two visible features and practise describing colour, size or texture.'],
                ['1. Teacher sets up stations where one needed label or adjective is held by a classmate. '
                 'Demonstrates a specific question to ask for it.',
                 '2. Pupils ask for help in two exchanges and then use the selected words to describe features '
                 'on two different cards.'],
                ['1. Teacher checks that each spoken phrase describes a visible feature, then observes one '
                 'request for attention and one request for help.',
                 '2. Pupils present two descriptions and make two appropriate requests. Teacher records '
                 'description accuracy and request suitability separately.']],
      'prior': 'Super Minds 1 SB p.78 topic reference. Teacher-created habitat cards: ocean–blue water and '
               'coral; jungle–tall trees; desert–dry sand; polar region–white snow. Ask ‘Could you help me '
               'choose a word?’',
      'diff': 'Support: Give paired picture/adjective choices and a request stem. Extend: Compare two features '
              'using an intelligible phrase.',
      'materials': 'Four original habitat picture cards, object adjectives and two request cue cards.',
      'opening': '1. Teacher: Show four habitat pictures and elicit one visible feature from each.\n'
                 '2. Pupils: Point to one feature and say a suitable adjective.',
      'closure': '1. Teacher: Point to one habitat picture and ask which feature the learner used.\n'
                 '2. Pupils: Share one description and one polite way to request help.',
      'objectives': 'Pupils give two intelligible descriptions of visible habitat features and make two '
                    'suitable requests for attention or help.',
      'criteria': 'Two habitat descriptions each identify and describe a visible feature; two appropriate '
                  'spoken requests in different exchanges.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 45: {'pin': '85ed8f3e364b895b3ab6fb6bba7aef6d5cc879230fe530b97f692510b91ee693',
      'steps': [['1. Teacher reads the text once and shows a picture of the sea and one of snowy mountains. '
                 'Models naming one thing of interest.',
                 '2. Pupils look or listen, then name two things, places or people they found interesting.'],
                ['1. Teacher models ‘small blue boat’ from the text, then asks pupils to describe the coat and '
                 'another illustrated item using suitable words.',
                 '2. Pupils select two objects and rehearse an accurate phrase for each. Partners check which '
                 'story object is being described.'],
                ['1. Teacher asks pupils to name two text details and describe two distinct objects without '
                 'repeating the model as a class.',
                 '2. Pupils point to where each detail appears and describe both objects. Teacher records '
                 'named details and descriptions separately.']],
      'prior': 'Original mini-text: ‘Aina lives near the sea. Ben lives near snowy mountains. Aina has a small '
               'blue boat. Ben has a warm red coat. They both like to play with friends.’',
      'diff': 'Support: Offer a picture and a choice of two adjectives. Extend: Explain which object they '
              'chose and why.',
      'materials': 'Original mini-text, sea/mountain pictures, boat/coat cards and adjective cues.',
      'opening': '1. Teacher: Show a picture of the sea beside one of snowy mountains. Ask pupils to notice a '
                 'difference.\n'
                 '2. Pupils: Name or point to a place they would like to hear about.',
      'closure': '1. Teacher: Invite pupils to show the story picture that interested them most.\n'
                 '2. Pupils: Name the detail and say one word about the related object.'},
 46: {'pin': '821a037451a96b6e5acca42efb1d8ae19bf5aa553cfd778031e76a239023ac84',
      'steps': [['1. Teacher displays a blank plan and models placing a practice icon after a full sentence '
                 'without giving an answer for the main task.',
                 '2. Pupils point to the three rooms and place one practice object where the spoken clue '
                 'indicates.'],
                ['1. Teacher reads the three sentences separately, gives thinking time and repeats each full '
                 'sentence once if needed.',
                 '2. Pupils draw or place a round table, two beds and a green sofa in the room each sentence '
                 'describes.'],
                ['1. Teacher checks location and detail for all three clues; asks pupils to choose one room '
                 'and describe an object with a suitable phrase.',
                 '2. Pupils submit the plan and describe one room aloud. Teacher records listening choices '
                 'separately from speaking.']],
      'prior': 'Original teacher-read script: ‘In the kitchen, there is a round table. In the bedroom, there '
               'are two beds. In the living room, there is a green sofa.’ Draw three labelled rooms; allow '
               'learners to select object icons instead of drawing.',
      'diff': 'Support: Replay a whole sentence while showing just two options. Extend: Dictate a new clue for '
              'a partner’s plan.',
      'materials': 'Blank three-room plan, object cards, pencils and original spoken script.',
      'closure': '1. Teacher: Display one correct match from the plan and invite a spoken clue.\n'
                 '2. Pupils: Recall one detail that helped them place an object.',
      'objectives': 'Pupils identify three spoken details by placing or drawing objects in a house plan and '
                    'describe one room orally.',
      'criteria': 'Three correctly placed objects with the stated detail and one intelligible room '
                  'description.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 47: {'pin': '7a33e9f5734ec431390e37ed762b2afb8c21bfb9c5570f629a9977978a244736',
      'steps': [['1. Teacher models using the word sofa to locate a detail in the text, then says how an '
                 'adjective can describe an object.',
                 '2. Pupils underline one text clue for a practice question and choose a suitable describing '
                 'word.'],
                ['1. Teacher provides four questions about sofa colour, kitchen chair count, the reading room '
                 'and where the cat sleeps.',
                 '2. Pupils find phrases supporting their answers, then write a sentence describing one object '
                 'from the text.'],
                ['1. Teacher checks at least three of four answers against the text and reads the written '
                 'description as a separate product.',
                 '2. Pupils point to the phrases supporting their answers and submit one accurate sentence '
                 'such as ‘The sofa is blue’.']],
      'prior': 'Original text, Nina’s House: ‘Nina lives in a little house. There is a blue sofa in the living '
               'room. There are two chairs in the kitchen. Nina reads in her bedroom. Her cat sleeps near the '
               'sofa.’',
      'diff': 'Support: Offer one highlighted search word and a sentence stem. Extend: Write an extra question '
              'supported by a printed phrase.',
      'materials': 'Original Nina’s House passage, four question cards, object pictures and exercise books.',
      'closure': '1. Teacher: Invite pupils to share the most useful printed clue.\n'
                 '2. Pupils: Read the clue or share a descriptive phrase.'},
 48: {'pin': '039e5c504596881ca65ad5f6b8e8a6fa991cb5a71a867cde21462fa7d73eb99f',
      'steps': [['1. Teacher marks the capital and full stop in both models and shows exactly which two parts '
                 'are joined by and or but.',
                 '2. Pupils arrange two pairs of phrase cards, choose a linking word and say how the result '
                 'changes meaning.'],
                ['1. Teacher offers a short message frame and two room picture prompts, one for addition and '
                 'one for contrast.',
                 '2. Pupils write two sentences, one with and and one with but, then mark the capital and end '
                 'stop in each.'],
                ['1. Teacher collects both sentences and checks that the words or phrases link sensibly, '
                 'judging sentence punctuation separately.',
                 '2. Pupils submit both sentences and point to the joined parts. Teacher records correct links '
                 'and complete sentence punctuation.']],
      'prior': 'Original models: ‘My bedroom has a bed and a desk.’ ‘My house is small but comfortable.’ '
               'Contrast joining two things with and and showing a contrast with but.',
      'diff': 'Support: Provide phrase cards to arrange before writing. Extend: Make a new contrasting '
              'sentence about another room.',
      'materials': 'Two original message cards, room pictures, two conjunction cards and exercise books.',
      'closure': '1. Teacher: Display an anonymous sentence and recap what the linking word does.\n'
                 '2. Pupils: Name the two joined parts and point to the final full stop.'}})

_Y2_EDITORIAL.update({49: {'pin': '99af9aa92c2aef96342e0191092b61e097bb27fefe85e8507fc244f9d16257b2',
      'steps': [['1. Teacher shows two animals and models describing one feature, not only naming a habitat.',
                 '2. Pupils choose a descriptive word or phrase and say which feature it matches.'],
                ['1. Teacher places the adjective cards with another pupil and demonstrates asking for a '
                 'needed word.',
                 '2. Pairs choose two animals. Each pupil asks for one missing word, then describes two '
                 'pictured features.'],
                ['1. Teacher observes two independent descriptions and one genuine request, checking both '
                 'appropriateness and clarity.',
                 '2. Pupils describe two animals and ask the partner for help once. Teacher records the two '
                 'kinds of evidence separately.']],
      'prior': 'SB p.79 topic reference. Original animal cards: large camel, black-and-white penguin, '
               'colourful parrot, large shark. Example: ‘It has long legs.’ Request: ‘Could you help me find a '
               'describing word?’',
      'diff': 'Support: Give two adjective choices and a question stem. Extend: Use two features to describe '
              'an animal without naming it.',
      'materials': 'Four original animal picture cards, adjective cards and a spoken request cue.',
      'opening': '1. Teacher: Reveal one animal picture and ask what learners notice.\n'
                 '2. Pupils: Point to one visible feature and say a word about it.',
      'closure': '1. Teacher: Display two descriptions and ask which is clearer.\n'
                 '2. Pupils: Say one helpful word or a polite request.'},
 50: {'pin': '9d4aef793035e7f96bc0c91007f55e68711e28a71bee3e8506324373519e2cb2',
      'steps': [['1. Teacher reads the original rhyme aloud and demonstrates a waddling gesture for the '
                 'penguin line.',
                 '2. Pupils choose gestures for the four animals; practise two without saying the rhyme if '
                 'they prefer.'],
                ['1. Teacher reads the penguin story without showing its order. Give pupils three event cards '
                 'and read the story again.',
                 '2. Pupils arrange the cards independently, then compare one choice with a partner.'],
                ['1. Teacher reads two rhyme lines again and observes two responses; separately checks the '
                 'story order from the shuffled cards.',
                 '2. Pupils mime or point for two lines and order the three events: walk, see seal, swim. '
                 'Teacher records both results.']],
      'prior': 'Original rhyme: ‘The penguin walks on snowy ground. / The parrot flies and looks around. / The '
               'camel walks on dunes so high. / The shark swims where the fish pass by.’ Story: First, a '
               'penguin walks on snow. Next, it sees a seal by the water. Finally, it swims home.',
      'diff': 'Support: Offer two gesture choices and a first/next/finally strip during practice. Extend: '
              'Suggest a different gesture for one line.',
      'materials': 'Original rhyme and short story, four animal pictures, three event cards.',
      'opening': '1. Teacher: Show a penguin picture and demonstrate a waddle.\n'
                 '2. Pupils: Guess the animal and choose a gesture for it.',
      'closure': '1. Teacher: Ask which action came last in the penguin story.\n'
                 '2. Pupils: Show it with a picture or a gesture.'},
 51: {'pin': '741660b769155d30c94711c299e635ed75f20e019aeb8480ed47dfc5a79ec13f',
      'steps': [['1. Teacher introduces the room icons and models listening for a number or place in one '
                 'complete sentence.',
                 '2. Pupils match a practice sentence to an icon and say which detail they heard.'],
                ['1. Teacher reads the five original sentences with a blank house picture. Model ‘My room has '
                 'a bed’, accepting fictional examples.',
                 '2. Pupils mark the five details heard and prepare two personal statements about a real or '
                 'imaginary home.'],
                ['1. Teacher checks table, two beds, sofa, stairs by hall and bathroom upstairs, then listens '
                 'to two statements per pupil.',
                 '2. Pupils submit detail choices and speak two intelligible personal statements. Teacher '
                 'judges evidence separately.']],
      'prior': 'SB p.80 topic reference. Original description: There is a table in the kitchen. There are two '
               'beds in the bedroom. There is a sofa in the living room. There are stairs near the hall. The '
               'bathroom is upstairs.',
      'diff': 'Support: Replay a full sentence and offer two choices. Extend: Include an extra object or '
              'location in a personal statement.',
      'materials': 'Original listening script, five room/detail picture pairs and two speaking cue cards.',
      'opening': '1. Teacher: Show an empty floor plan and name two of its rooms.\n'
                 '2. Pupils: Point to those rooms and name one familiar object.',
      'closure': '1. Teacher: Ask which word told pupils where the bathroom was.\n'
                 '2. Pupils: Say one remembered place detail.'},
 52: {'pin': 'dee3216aa73b794ade658da544b05bcd86fce3cc219de4ebca8424d18b09bd7c',
      'steps': [['1. Teacher models using the text to answer one detail question, then demonstrates finding '
                 'one picture-dictionary entry and its heading.',
                 '2. Pupils point to a supporting phrase and practise using an index or alphabetical entry.'],
                ['1. Teacher gives five questions: owner, house size, table shape, sofa colour and number of '
                 'beds; assigns rooms and objects as dictionary headings.',
                 '2. Pupils answer the questions, look up four entries, record evidence and sort words under '
                 'two headings.'],
                ['1. Teacher checks four of five text details and asks each pupil to demonstrate one lookup; '
                 'checks the complete list and sort.',
                 '2. Pupils submit answers plus the four entries: kitchen and bedroom as rooms, bed and sofa '
                 'as objects.']],
      'prior': 'SB p.81 topic reference. Original text: Tom has a small house. His kitchen has a round table. '
               'There is a blue sofa in the living room. Two beds are upstairs. Tom likes to read in his '
               'bedroom.',
      'diff': 'Support: Tab the picture dictionary and underline one clue word. Extend: Look up an extra '
              'object and justify its category.',
      'materials': 'Original text, a picture dictionary or original indexed entries for bed, sofa, kitchen and '
                   'bedroom.',
      'opening': '1. Teacher: Show the original house picture and introduce Tom.\n'
                 '2. Pupils: Predict one object they may read about.',
      'closure': '1. Teacher: Ask for one word from each dictionary category.\n'
                 '2. Pupils: Say one room word and one object word.'},
 53: {'pin': 'ab809794f3ce5d5703161aa8218e329ab4f44876561b2a1945327af81038dc87',
      'steps': [['1. Teacher role-plays getting attention and asking for help, then asks one short question '
                 'using Plan A.',
                 '2. Pupils choose a suitable request and respond to a practice question using the picture.'],
                ['1. Teacher gives partners different plans and withholds one label so a real request is '
                 'needed. Partners take turns giving picture clues.',
                 '2. Each pupil makes two requests for attention/help and practises responding when a partner '
                 'speaks.'],
                ['1. Teacher shows Plan A and asks ‘Where is the sofa?’, ‘How many beds are there?’ and ‘Is '
                 'there a table in the kitchen?’',
                 '2. Pupils answer the three questions and demonstrate two appropriate requests. Teacher '
                 'records these skills separately.']],
      'prior': 'Original Plan A: kitchen–one table; bedroom–one bed; living room–one sofa. Plan B: kitchen–two '
               'chairs; bedroom–two beds; living room–two sofas. Requests: ‘Excuse me, can I try?’ and ‘Could '
               'you help me check the picture?’',
      'diff': 'Support: Use a single request starter and two picture choices. Extend: Ask for a specific '
              'missing detail without a cue.',
      'materials': 'Two house plans, room icons and spoken request cue cards.',
      'opening': '1. Teacher: Display two house plans and pretend one label is missing.\n'
                 '2. Pupils: Suggest a polite way to ask a classmate for it.',
      'closure': '1. Teacher: Invite volunteers to recall a useful request.\n'
                 '2. Pupils: Say when they might use the request.'},
 54: {'pin': 'cbce744367f2ea6cdd040be79bb3afebacce1ccb565822f5aac685049086957a',
      'steps': [['1. Teacher contrasts an instruction starting with an action verb with a statement describing '
                 'an object.',
                 '2. Pupils sort five spoken or printed examples and justify one choice using its opening '
                 'word.'],
                ['1. Teacher gives a route and two object pictures; models making an instruction a partner can '
                 'actually follow.',
                 '2. Pupils write three short instructions for the route and two descriptions. Partners try '
                 'one instruction and match one description.'],
                ['1. Teacher checks three instructions for clear action and two descriptions for appropriate '
                 'object words or phrases.',
                 '2. Pupils submit all five sentences. Teacher records the two types separately and gives one '
                 'targeted correction.']],
      'prior': 'Original house plan: bedroom–bed/lamp; kitchen–table/two chairs; living room–sofa. Instruction '
               'models: ‘Open the door.’ ‘Go to the kitchen.’ ‘Put the book on the table.’ Description model: '
               '‘There is a lamp in the bedroom.’',
      'diff': 'Support: Offer two action-word cards and a description frame. Extend: Add location or quantity '
              'without changing the task.',
      'materials': 'House plan, action and object cards, exercise books and a short editing checklist.',
      'opening': '1. Teacher: Mime opening a door, then show a picture of a lamp.\n'
                 '2. Pupils: Say whether each example shows an action or an object.',
      'closure': '1. Teacher: Read one anonymous instruction and one description.\n'
                 '2. Pupils: Say which one tells them what to do.'},
 55: {'pin': '12b619ec22ed63b62546b297301a0cdea612ce35c814926a767587ba2d197d97',
      'steps': [['1. Teacher performs the chant, models changing one line without losing its meaning, then '
                 'speaks the three ordered instructions.',
                 '2. Pupils echo the chant, choose a different room or action and rehearse the order with '
                 'pictures.'],
                ['1. Teacher puts learners in pairs, explains the chant and speaking tasks are separate, and '
                 'models checking that instructions are in a sensible order.',
                 '2. Pupils create and perform a variation, then give a partner three spoken instructions to '
                 'follow before swapping roles.'],
                ['1. Teacher hears each pupil’s original chant line in context and listens to a separate '
                 'three-step spoken sequence.',
                 '2. Pupils perform a meaningful change and give three understandable instructions in logical '
                 'order. Teacher scores each skill separately.']],
      'prior': 'Original chant: ‘Open the door, come inside. / Look at the stairs, they’re very wide. / In the '
               'kitchen, cook and eat. / In the bedroom, rest your feet.’ Model sequence: ‘Open the door. Walk '
               'to the kitchen. Put the cup on the table.’',
      'diff': 'Support: Offer a chant frame and three picture positions. Extend: Create a second line or use a '
              'new route.',
      'materials': 'Original chant, room/action cards and a three-position sequencing strip.',
      'opening': '1. Teacher: Tap a beat and show a door and staircase.\n'
                 '2. Pupils: Mime one action while keeping the beat.',
      'closure': '1. Teacher: Ask a volunteer for the first instruction from their route.\n'
                 '2. Pupils: Show its action without saying the rest of the sequence.'},
 56: {'pin': '63b9745576b96d9fe5aadb794c2340ac1073bca0f523ab38de219b166c7c7dd4',
      'steps': [['1. Teacher presents clothing pictures and models responding to one full spoken instruction '
                 'by choosing the right item.',
                 '2. Pupils point to the item heard and practise distinguishing colour details where two items '
                 'look similar.'],
                ['1. Teacher sets up a printed sentence game with two cards and demonstrates how pupils read, '
                 'choose and act without the sentence being read aloud to them.',
                 '2. Pupils take turns choosing and reading a simple printed card, then matching both '
                 'sentences to a picture or action.'],
                ['1. Teacher reads five spoken cues in mixed order and keeps the reading-game choices separate '
                 'from listening results.',
                 '2. Pupils select four or more correct spoken details and independently match both printed '
                 'game cards. Teacher records evidence and any support.']],
      'prior': 'SB p.82 topic reference. Original spoken cues: Put on your shirt. Find the blue shoes. Show me '
               'the red hat. Point to the yellow dress. Find the green socks. Original printed game: ‘Put on '
               'your socks.’ ‘Find the blue shoes.’',
      'diff': 'Support: Use two picture choices and a whole-sentence reread. Extend: Pick a game card and show '
              'a classmate an appropriate action.',
      'materials': 'Five clothing picture choices, two printed sentence-game cards and two place mats.',
      'opening': '1. Teacher: Show different coloured clothes and name one item.\n'
                 '2. Pupils: Point to the item and name one other colour.',
      'closure': '1. Teacher: Ask pupils which printed card they liked acting out.\n'
                 '2. Pupils: Point to a card and show its action.',
      'objectives': 'Pupils identify four of five spoken clothing details and independently read two simple '
                    'printed sentence cards in a clothing game.',
      'criteria': 'Four of five spoken cues matched correctly and both printed game cards matched to the right '
                  'picture or action.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 57: {'pin': 'eb4d309cb004444cee97bafa66fe68d6864fa22b555926712f6a3c6f1e2fec13',
      'steps': [['1. Teacher models asking what a partner likes; shows two pictures and asks a complete '
                 'supported question.',
                 '2. Pupils practise asking one question and give a relevant answer or picture response.'],
                ['1. Teacher gives each partner a different set of pictures and asks them to find out two '
                 'preferences using their own questions.',
                 '2. Pupils ask both questions, listen to answers and swap roles. Each checks one answer '
                 'before reporting.'],
                ['1. Teacher listens for two independent questions and asks three short supported oral '
                 'questions using clothing pictures.',
                 '2. Pupils ask two clear preference questions and answer all three oral questions. Teacher '
                 'notes the speaking and listening evidence separately.']],
      'prior': 'SB p.83 topic reference. Original clothes: blue shirt, black trousers, white shoes, red dress, '
               'yellow hat and green shoes. Models: ‘Do you like this cap?’ ‘Do you like these shoes?’ ‘Yes, I '
               'do.’ ‘No, I don’t.’',
      'diff': 'Support: Offer ‘Do you like…?’ and two pictures. Extend: Ask why a partner likes an item.',
      'materials': 'Six clothing pictures, preference prompts and a pair interview card.',
      'opening': '1. Teacher: Hold up two clothing pictures and state a preference.\n'
                 '2. Pupils: Choose one picture they prefer and show it.',
      'closure': '1. Teacher: Ask for one question that helped them learn a preference.\n'
                 '2. Pupils: Repeat a useful question or share an answer.',
      'objectives': 'Pupils ask two basic questions about clothing preferences and respond to three short '
                    'supported questions.',
      'criteria': 'Two intelligible personal preference questions and three appropriate answers to supported '
                  'oral questions.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 58: {'pin': '2a3faa7f202c43ef440897f5c1d3e23b57b69976fdd60b46081f6e848c8fb480',
      'steps': [['1. Teacher slides across three sounds to blend cap and models pulling it apart using one '
                 'counter per sound.',
                 '2. Pupils blend cap and hat from separated sounds, then say each sound on its own strip.'],
                ['1. Teacher contrasts three sounds in sock with four in stop and models not adding a vowel to '
                 '/s/ or /t/.',
                 '2. Pupils build both sound patterns, blend the four words aloud and segment them again from '
                 'the spoken form.'],
                ['1. Teacher shows the printed cards and gives separated sounds for blending. Then hides the '
                 'cards and says whole words in a different order for segmenting.',
                 '2. Pupils blend and segment all four. Teacher records both counts and any prompt level.']],
      'prior': 'Original phonics cards: cap /k/ /æ/ /p/; hat /h/ /æ/ /t/; sock /s/ /ɒ/ /k/; stop /s/ /t/ /ɒ/ '
               '/p/. ck represents one sound; initial /s/ and /t/ in stop are two sounds.',
      'diff': 'Support: Move counters one by one, then remove them. Extend: Work out how many sounds come '
              'before the vowel in a new word.',
      'materials': 'Four original picture/word cards, counters and three-/four-box sound strips.',
      'opening': '1. Teacher: Show a cap and stretch the sounds without naming the letters.\n'
                 '2. Pupils: Tap once for each sound they hear.',
      'closure': '1. Teacher: Hold up sock and stop, asking which has four sounds.\n'
                 '2. Pupils: Choose a word and tap its sound count.',
      'objectives': 'Pupils blend four printed words from phonemes and segment the same four familiar words '
                    'into individual sounds.',
      'criteria': 'Four correct blends and four correct segmentations, recorded separately.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 59: {'pin': '8d42cfa7972b8a922d4e2fdc93ba74480ca67dfe0f883ce0942331f99f4dec45',
      'steps': [['1. Teacher names the letters in cap, contrasts a letter name with a sound and models look, '
                 'cover, write and check.',
                 '2. Pupils name letters on the four practice cards and rehearse spellings using pictures.'],
                ['1. Teacher offers four picture-guided sentence gaps and models using the sense of a sentence '
                 'before spelling the word.',
                 '2. Pupils fill gaps for cap, hat, socks and shoes, then say the letter names in the printed '
                 'check card.'],
                ['1. Teacher removes the word bank, checks four guided spellings and asks each pupil to name '
                 'the letters in all four printed words.',
                 '2. Pupils submit work and name letters from the check cards. Teacher records spelling and '
                 'letter naming separately.']],
      'prior': 'Original spelling cards: cap, hat, socks, shoes. Models: ‘I have a blue cap.’ ‘I wear black '
               'shoes.’ Separate naming letters from saying phonemes.',
      'diff': 'Support: Use a letter-order strip during rehearsal. Extend: Add a clothing colour without '
              'copying a model.',
      'materials': 'Four clothing picture/word cards, four guided sentence strips and an editing checklist.',
      'opening': '1. Teacher: Display the word hat beside a picture and point to its first letter.\n'
                 '2. Pupils: Say the letter name, then predict the next one.',
      'closure': '1. Teacher: Ask pupils to name a letter they found tricky.\n'
                 '2. Pupils: Name that letter and point to it in a familiar word.',
      'objectives': 'Pupils spell four familiar clothing words in guided writing and name the letters in the '
                    'same four printed words.',
      'criteria': 'Four target words correctly spelled in the guided gaps and the letters correctly named in '
                  'all four printed words.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 60: {'pin': 'ffb6a466ba62e0b6f5354cc0db82e1c185f6efb57b139657300676120c5d3d81',
      'steps': [['1. Teacher reads the text, then models naming one person, thing or action that is of '
                 'interest.',
                 '2. Pupils choose and name a text detail and point to the word or picture showing it.'],
                ['1. Teacher presents four familiar clothing words, practises look–cover–write–check and '
                 'models filling one practice gap.',
                 '2. Pupils locate another text detail, practise spelling the four target words and complete a '
                 'short picture-guided sentence.'],
                ['1. Teacher asks pupils individually to name three text details, then gives four guided '
                 'spelling gaps without the word bank.',
                 '2. Pupils name three relevant details and write cap, shoes, jacket and socks from cues. '
                 'Teacher records naming and spelling separately.']],
      'prior': 'Original mini-text: ‘Mia likes her red cap. Ben likes his blue shoes. Mia puts on her jacket. '
               'Ben picks up his socks.’ Use cap, shoes, jacket and socks as the four spelling words.',
      'diff': 'Support: Reread one line and offer a picture cue. Extend: Create a short phrase about one '
              'character’s clothing.',
      'materials': 'Original mini-text, four clothing pictures and guided spelling slips.',
      'opening': '1. Teacher: Show pictures of a cap and shoes and introduce Mia and Ben.\n'
                 '2. Pupils: Predict which item each character might like.',
      'closure': '1. Teacher: Ask pupils to name a detail they remember from the text.\n'
                 '2. Pupils: Share the detail and spell one familiar clothing word.',
      'objectives': 'Pupils name three people, things or actions in a short text and spell four familiar '
                    'clothing words in guided writing.',
      'criteria': 'Three accurate details named from the text and four guided spellings correct.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'}})

_Y2_EDITORIAL.update({61: {'pin': 'f4f7f06344a182e488b873ea1e0c0072a6e50a5513265b28a519e05094f455d3',
      'steps': [['1. Teacher shows the pictures and models answering a short question using the clothing '
                 'detail seen or heard.',
                 '2. Pupils answer one practice question about a pictured item and point to the evidence.'],
                ['1. Teacher says ‘Which pair should I pick?’ while pointing to shoes, and ‘I need this before '
                 'I go out’ while miming putting on a hat.',
                 '2. Pupils choose the intended item for each message and show the gesture or picture cue that '
                 'helped.'],
                ['1. Teacher asks five short oral questions: Aina’s shirt, trousers and shoes colours, Ben’s '
                 'shirt colour and whether Ben has a hat.',
                 '2. Pupils answer four or more correctly and show evidence for two cue-based message choices. '
                 'Teacher records both skills separately.']],
      'prior': 'Original pictures: Aina wears a red shirt, blue trousers, white shoes and a yellow hat. Ben '
               'wears a green shirt, black trousers and brown shoes; no hat. Use two extra picture choices for '
               'the message task.',
      'diff': 'Support: Repeat the whole question and offer two visual choices. Extend: Deliver a short '
              'message with one helpful visual clue.',
      'materials': 'Two original outfit pictures, clothes cards, two response picture pairs.',
      'closure': '1. Teacher: Ask which visual clue helped identify a message.\n'
                 '2. Pupils: Point to the cue or repeat one answer.',
      'titles': ['Activity 1 — Listen to clothing questions', 'Activity 2 — Use a visual clue'],
      'objectives': 'Pupils answer four of five short supported oral questions and interpret two spoken '
                    'messages using visual clues.',
      'criteria': 'At least four correct answers to five supported questions, plus two accurate '
                  'interpretations of spoken messages using visual cues.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 62: {'pin': '92c926b5360e10262c1871424dc6839223837ee1bca731abfaa89f0dc5a8bb3f',
      'steps': [['1. Teacher role-plays asking a classmate’s preference and models a nod or point that invites '
                 'their partner to continue.',
                 '2. Pupils choose a clothing card and practise a question and one meaningful non-verbal '
                 'response.'],
                ['1. Teacher gives each pupil two clothing choices; both pupils must find out a real '
                 'preference before revealing their own choices.',
                 '2. Pupils each ask two basic questions and use two gestures or points that respond to the '
                 'partner’s answers and keep the turn going.'],
                ['1. Teacher observes an individual exchange and checks that both questions ask about a '
                 'preference, not just name a pictured item.',
                 '2. Pupils ask two intelligible questions and show two suitable non-verbal responses. Teacher '
                 'records the two targets separately.']],
      'prior': 'Original shop cards: cap, dress, shoes, shirt and trousers. Models: ‘Do you like this cap?’ '
               '‘Which shoes do you like?’ Suitable responses: nod, point to one option or gesture for a '
               'partner to continue.',
      'diff': 'Support: Offer one repeatable question stem and two pictures. Extend: Ask a follow-up based on '
              'the partner’s answer.',
      'materials': 'Clothing picture cards and two preference cue cards per pair.',
      'closure': '1. Teacher: Invite pupils to share one question that uncovered a preference.\n'
                 '2. Pupils: Say the question and show an appropriate partner response.',
      'titles': ['Activity 1 — Ask about a preference', 'Activity 2 — Keep the exchange going'],
      'objectives': 'Pupils ask two questions about a partner’s clothing preferences and use two suitable '
                    'non-verbal responses to keep an exchange going.',
      'criteria': 'Two intelligible questions about clothing preferences and two fitting non-verbal responses '
                  'in short exchanges.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 63: {'pin': '0c563a48b6b0622303b45e0e1373ddb1c9c4344e3356184a9c5b5207c5547745',
      'steps': [['1. Teacher rereads ‘Her brother wears a green shirt’ to identify whose shirt it is, then '
                 'models reading past scarlet to find the item.',
                 '2. Pupils point to the relevant phrase and say or select the item without needing the '
                 'unfamiliar colour word.'],
                ['1. Teacher asks about destination, T-shirt colour, shorts colour, shoes colour and what Maya '
                 'takes. Prompts a second reread when meanings are unclear.',
                 '2. Pupils mark two phrases they reread and answer all five questions. Pairs compare one '
                 'piece of evidence before checking independently.'],
                ['1. Teacher checks at least four of five details and observes two rereads, including a '
                 'successful pass over one nonessential word.',
                 '2. Pupils submit the answers and show their reading marks; teacher records detail accuracy '
                 'and strategy use separately.']],
      'prior': 'Original passage: ‘Maya goes to the park. She wears a yellow T-shirt, blue shorts and white '
               'shoes. She takes a scarlet hat. Her brother wears a green shirt.’ Show ‘scarlet’ as a '
               'nonessential word when asking what she takes.',
      'diff': 'Support: Reveal one sentence at a time and give a highlighted first word. Extend: Write an '
              'extra question answered by the passage.',
      'materials': 'Printed original passage, five detail questions and marking strips for two rereading '
                   'phrases.',
      'closure': '1. Teacher: Ask which phrase they reread to check a detail.\n'
                 '2. Pupils: Read or point to the phrase and name one detail.',
      'titles': ['Activity 1 — Reread for detail', 'Activity 2 — Read past an unfamiliar word'],
      'objectives': 'Pupils find four explicit details, reread two printed phrases, and skip one nonessential '
                    'unfamiliar word without losing the sentence meaning.',
      'criteria': 'Four of five explicit details located, two useful rereads and one successful skip of a '
                  'nonessential unfamiliar word.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 64: {'pin': 'beb68db425bd0dc76d4b46123a516f827f6d3f8c4cb4b0d356bab06e9d066ab3',
      'steps': [['1. Teacher turns an action card into one instruction and shows its capital and stop. '
                 'Distinguishes an instruction from a comment.',
                 '2. Pupils try one oral instruction and correct the starter example on a shared board.'],
                ['1. Teacher presents three new picture prompts and models a quick check for an action word, '
                 'clear meaning and complete punctuation.',
                 '2. Pupils write three instructions for a partner to follow, then reread each and repair '
                 'capitals or stops if needed.'],
                ['1. Teacher checks the meaning of all three imperatives and separately checks that every '
                 'entry starts with a capital and ends with a stop.',
                 '2. Pupils submit their three instructions and act out one written instruction from a '
                 'partner.']],
      'prior': 'Original models: ‘Put on your blue shirt.’ ‘Wear your black trousers.’ ‘Take off your white '
               'shoes.’ Editing example: ‘put on your cap’ → ‘Put on your cap.’',
      'diff': 'Support: Provide verb starters and large picture cues. Extend: Add a clothing colour without '
              'losing the instruction meaning.',
      'materials': 'Four clothing/action cards, one guided sentence strip per learner and exercise books.',
      'closure': '1. Teacher: Display a correct instruction and recap its capital and end stop.\n'
                 '2. Pupils: Read the instruction or show the action.',
      'titles': ['Activity 1 — Model a short instruction', 'Activity 2 — Write and proofread']},
 65: {'pin': '85b7ae1ed89d5d985e096a8165d2dc35a090cbe04790de5ed3c3e26135f28ceb',
      'steps': [['1. Teacher says the verse with a steady beat, models one pause and reads the first two '
                 'printed lines again.',
                 '2. Pupils echo the lines and point to familiar words that help link each line to a picture.'],
                ['1. Teacher underlines hat/head and blue shoes, demonstrating how to continue reading without '
                 'stopping to define upon or tread.',
                 '2. Pupils reread both lines, choose a meaning picture for each and rehearse at least three '
                 'lines with a partner.'],
                ['1. Teacher hears each pupil perform three lines and checks two independent choices about the '
                 'reread lines.',
                 '2. Pupils perform, then show the familiar words that helped them understand both lines. '
                 'Teacher records performance and reading separately.']],
      'prior': 'Original verse: ‘My red hat sits upon my head. / My blue shoes take me where I tread. / My '
               'yellow shirt is bright and new. / I smile and wave hello to you.’ Meaning cues: hat/head; '
               'shoes/walking. Do not preteach upon or tread.',
      'diff': 'Support: Provide a line strip and beat cues. Extend: Replace one adjective while keeping the '
              'rhythm.',
      'materials': 'Four-line printed verse, two picture-choice pairs and rhythm taps.',
      'closure': '1. Teacher: Ask which familiar words helped them understand a line.\n'
                 '2. Pupils: Point to those words and say or show the line’s meaning.',
      'titles': ['Activity 1 — Say the verse', 'Activity 2 — Reread for meaning']},
 66: {'pin': 'd223b407941a447fe581bcffeac917dfdd99d9ae4ce8f853a811f8a321a4397d',
      'steps': [['1. Teacher invites pupils to look at the p.84 illustration and models describing one '
                 'pictured garment with a colour and noun.',
                 '2. Pupils point to the item and practise one suitable phrase, for example ‘pink hat’.'],
                ['1. Teacher delivers two short messages while pointing or gesturing; the spoken words alone '
                 'do not identify the exact object.',
                 '2. Pupils select the intended item twice, then take turns describing two different pictured '
                 'items to a partner.'],
                ['1. Teacher delivers two new clue-based utterances and observes each pupil giving two '
                 'intelligible descriptions of clothing objects.',
                 '2. Pupils select the two matching pictures and describe two items. Teacher records '
                 'visual-cue understanding and descriptions separately.']],
      'prior': 'SB p.84 uses clothing pictures and a song, then a colour-of-clothes speaking task. Use '
               'Activity 2 picture as a visual reference. Original spoken cue examples: ‘I mean this one’ '
               'while pointing to a hat; ‘It goes on both feet’ while gesturing at a pair of socks.',
      'diff': 'Support: Use two picture choices and one colour word cue. Extend: Link a colour and another '
              'visible detail when describing.',
      'materials': 'SB p.84 illustration, two teacher cue cards and four colour/clothing picture prompts.',
      'closure': '1. Teacher: Point to a clothing picture and ask which detail helped.\n'
                 '2. Pupils: Choose a garment and share a short description.',
      'titles': ['Activity 1 — Describe pictured clothing', 'Activity 2 — Listen with visual cues'],
      'objectives': 'Pupils interpret two spoken messages using visual clues and give two intelligible '
                    'descriptions of pictured clothing objects.',
      'criteria': 'Two spoken messages understood using visual cues and two intelligible descriptions of '
                  'pictured clothing objects.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 67: {'pin': 'df8730b9e0882169af226db8f168700b2ec38e5dd799688deec1ef5e3264d38c',
      'steps': [['1. Teacher models a guessing-game question about a partner or role character and the capital '
                 'and stop in one response sentence.',
                 '2. Pupils practise asking one question from a picture and show where a model statement '
                 'starts and ends.'],
                ['1. Teacher assigns different outfits, asks pupils to find out two details without seeing the '
                 'partner’s card, then models turning one answer into a sentence.',
                 '2. Pupils ask two questions, listen to the replies and write two statements based on the '
                 'information they found.'],
                ['1. Teacher hears each pupil’s two independent questions and checks appropriate capitals and '
                 'stops in both written statements.',
                 '2. Pupils ask both questions and submit both statements. Teacher records the two types of '
                 'evidence separately.']],
      'prior': 'SB p.85 includes a clothing guessing game, Activity 3. Models: ‘Are you wearing a blue shirt?’ '
               '‘What colour are your shoes?’ ‘She is wearing a green dress.’ ‘He is wearing black shoes.’',
      'diff': 'Support: Provide a question starter and two object choices. Extend: Ask a follow-up and write '
              'one additional sentence.',
      'materials': 'SB p.85 Activity 3 picture or original outfit cards, question stems and guided writing '
                   'strips.',
      'closure': '1. Teacher: Display one anonymous statement and recap the punctuation.\n'
                 '2. Pupils: Share a question or point to a capital and stop.',
      'titles': ['Activity 1 — Model a guessing question', 'Activity 2 — Ask and write'],
      'objectives': 'Pupils ask two questions to find out personal information and write two guided statements '
                    'with correct capitals and full stops.',
      'criteria': 'Two understandable questions for personal information and two written statements with '
                  'appropriate capitals and full stops.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 68: {'pin': 'cdbab208a78e3bfe83defde47ff485f3528d70d85576019aa9164c46db15422f',
      'steps': [['1. Teacher previews the story title and the first pictures; asks pupils to predict why a '
                 'person might need to say sorry.',
                 '2. Pupils look at the opening and read or listen to the opening lines; make one prediction '
                 'using the illustration.'],
                ['1. Teacher guides a second read of all eight panels, including the top of p.87. Gives three '
                 'gist options: an apology after a mistake, buying a new coat, or looking for a pet.',
                 '2. Pupils choose the central idea and point to one speech bubble or line that supports it; '
                 'partners then locate five written details.'],
                ['1. Teacher checks the gist, then asks who has the look-alike cap, what the girl suggests, '
                 'whether Gary agrees, whom the boy apologises to, and how Gary replies. Pupils point to a '
                 'speech bubble for each.',
                 '2. Pupils choose the gist and locate at least four of five dialogue details. Teacher records '
                 'gist and details separately.']],
      'prior': 'Super Minds 1 SB pp.86–87, Activity 1, picture story The cap. The child mistakenly thinks Gary '
               'has his cap, sees a bird take a cap, then finds his own cap under a chair and apologises. Use '
               'the book text; supplementary gist and detail questions are original.',
      'diff': 'Support: Work through two panels at a time and show the line to reread. Extend: Explain how the '
              'last two panels change the reader’s first impression.',
      'materials': 'SB pp.86–87 Activity 1, three teacher-made gist choices, and five detail prompts.',
      'opening': '1. Teacher: Show the first picture at the top of p.86 and ask what the boy is looking for.\n'
                 '2. Pupils: Point to a clue and predict what may happen.',
      'closure': '1. Teacher: Return to the final panel and revisit the class prediction.\n'
                 '2. Pupils: Tell why the boy needed to apologise.',
      'titles': ['Activity 1 — Predict from the story', 'Activity 2 — Reread for gist and details']},
 69: {'pin': '6973a0bad67230cd0a72b410b0d01f4c9785acfb81e7d0a12057da61e2fbe648',
      'steps': [['1. Teacher demonstrates a capital and full stop, then shows what two words or phrases and '
                 'joins in a model.',
                 '2. Pupils mark the sentence beginning/end and join one object pair with and.'],
                ['1. Teacher gives three short clothing prompts, two requiring a pair of things or qualities '
                 'joined by and.',
                 '2. Pupils write three statements, linking words or phrases in two, then proofread their own '
                 'work.'],
                ['1. Teacher checks capitals and stops in all three and whether and makes sense in the two '
                 'linked statements.',
                 '2. Pupils submit three statements and point to what is joined in the two examples. Teacher '
                 'records punctuation and conjunction use separately.']],
      'prior': 'Original outfit: red shirt, blue shorts and white shoes. Edit ‘he is wearing a red shirt’ → '
               '‘He is wearing a red shirt.’ Joining models: ‘a red shirt and blue shorts’; ‘white and clean’.',
      'diff': 'Support: Use picture cues and a sentence beginning. Extend: Add a fourth statement containing a '
              'different joined pair.',
      'materials': 'One clothing picture, three writing prompts and a punctuation/conjunction checklist.',
      'closure': '1. Teacher: Ask what two ideas and joined in one example.\n'
                 '2. Pupils: Point to both joined parts and the end stop.',
      'titles': ['Activity 1 — Notice punctuation and conjunctions', 'Activity 2 — Write linked statements'],
      'objectives': 'Pupils correctly punctuate three guided clothing statements and join words or phrases '
                    'using and in two.',
      'criteria': 'Appropriate capitals and full stops in all three guided statements and a suitable use of '
                  'and to link words or phrases in two.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 70: {'pin': '2d7a306751c2eda357dd0e7ee96fb16158b739295327dfa371a6c855f4c79122',
      'steps': [['1. Teacher tells the short story and models naming a person, an object or an action from it.',
                 '2. Pupils choose one thing they notice and name it using a picture or a printed clue.'],
                ['1. Teacher speaks two short ambiguous messages, using one picture and one clearly visible '
                 'gesture to communicate the meaning.',
                 '2. Pupils select the intended item or action and show which visual clue helped; then name '
                 'three details from the story.'],
                ['1. Teacher checks three named story elements and changes the order of the two cue-based '
                 'messages for an individual check.',
                 '2. Pupils name three relevant details and choose two appropriate message responses. Teacher '
                 'records evidence separately.']],
      'prior': 'Original story: ‘Ali wears a blue shirt. Sara drops her red hat. Ali picks it up and gives it '
               'back. Sara says sorry. Ali smiles.’ Original listening cues: ‘It’s this one’ while pointing; '
               '‘What should we do now?’ with a returning gesture.',
      'diff': 'Support: Show one picture pair at a time. Extend: Give a partner a short spoken cue with a '
              'useful gesture.',
      'materials': 'Teacher-created story, hat and clothing picture cards, two visual listening response '
                   'strips.',
      'closure': '1. Teacher: Ask pupils which event or object stood out in the story.\n'
                 '2. Pupils: Name one story element and show a clue for it.',
      'titles': ['Activity 1 — Name details in a story', 'Activity 2 — Interpret visual clues'],
      'objectives': 'Pupils name three people, things or actions in a short story and interpret two spoken '
                    'messages with visual support.',
      'criteria': 'Three people, things or actions accurately named from the story and two correct '
                  'interpretations of spoken messages with visual cues.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 71: {'pin': '6df9334f9da85bf6952bfdea81613a2b2eed0e573a4679f872991bccb8277f26',
      'steps': [['1. Teacher pronounces the five clothing words clearly and models hearing /ʃ/ at the '
                 'beginning of shirt, not naming its letters.',
                 '2. Pupils listen and say each first sound; sort pictures by initial phoneme during '
                 'practice.'],
                ['1. Teacher stretches hat and sock, then models hearing two consonants before the vowel in '
                 'stop.',
                 '2. Pupils move one counter for each sound in the three examples and repeat each sound '
                 'without using letter names.'],
                ['1. Teacher gives the five spoken words in a fresh order, then says three whole words for '
                 'phoneme segmentation without showing the answer.',
                 '2. Pupils produce four of five initial sounds and segment at least two of three words. '
                 'Teacher records results and any prompt level separately.']],
      'prior': 'Original pictures in listening order: socks /s/, shirt /ʃ/, hat /h/, shoes /ʃ/, skirt /s/. '
               'Segment hat /h/ /æ/ /t/; sock /s/ /ɒ/ /k/; stop /s/ /t/ /ɒ/ /p/. Use one counter per sound, '
               'not one per letter.',
      'diff': 'Support: Give sound mats and point one box at a time. Extend: Segment an additional familiar '
              'word, such as cap.',
      'materials': 'Five clothing pictures, counters and three-/four-box sound mats.',
      'closure': '1. Teacher: Say one clothing word and ask what sound comes first.\n'
                 '2. Pupils: Say its first sound or tap the sounds in hat.',
      'titles': ['Activity 1 — Hear first sounds', 'Activity 2 — Segment spoken words']},
 72: {'pin': 'bbb5fa7201c71e9432516edd1426b28d886ee42579d051ac273af7160d663100',
      'steps': [['1. Teacher demonstrates three short instructions and how a listener’s nod or point can keep '
                 'the exchange moving.',
                 '2. Pupils order the picture cards and rehearse giving or following one command.'],
                ['1. Teacher gives partners two different sequences and asks them to speak without showing '
                 'their own order. Partners switch roles.',
                 '2. Each pupil gives three commands in sensible order and responds non-verbally twice while '
                 'their partner speaks.'],
                ['1. Teacher observes a fresh three-step sequence and two listener gestures; checks that each '
                 'gesture matches the message and allows a follow-on turn.',
                 '2. Pupils provide the sequence and show both appropriate responses. Teacher rates the two '
                 'skills separately.']],
      'prior': 'Original sequence: ‘Pick up the shirt. Put on the shirt. Show me your shoes.’ Response ideas: '
               'nod to show understanding, point to a requested item or show readiness to continue.',
      'diff': 'Support: Provide a first/next/finally strip and response examples. Extend: Give a four-step '
              'sequence without a picture order.',
      'materials': 'Three sequence cards, clothing pictures or dress-up props, and two response cue cards.',
      'closure': '1. Teacher: Ask which gesture helped a partner know to continue.\n'
                 '2. Pupils: Show the gesture and give the first instruction again.',
      'titles': ['Activity 1 — Model an instruction sequence', 'Activity 2 — Give and follow commands'],
      'objectives': 'Pupils give a three-step clothing instruction sequence and use two suitable non-verbal '
                    'responses to keep an exchange going.',
      'criteria': 'Three basic instructions in a logical order and two appropriate non-verbal responses that '
                  'keep the exchange going.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'}})

_Y2_EDITORIAL.update({73: {'pin': '230b6dd616d325ab5f98fab5d82c8ceae68b6eb24fdbd214f3b93d30a3a2d48e',
      'steps': [['1. Teacher stretches hat, moving one counter for beginning, middle and final sounds, then '
                 'models smoothly blending the same sounds.',
                 '2. Pupils sound out hat using the positions, then blend the three sounds to read it.'],
                ['1. Teacher guides red and cap with three sound positions, then removes picture clues when '
                 'pupils practise blending.',
                 '2. Pupils say first, medial and final sounds for the two words and use a finger sweep to '
                 'blend all three printed words.'],
                ['1. Teacher gives the three words in a different order, asking for positional sounds first '
                 'and presenting printed words separately for blending.',
                 '2. Pupils sound out the three positions for all three words and blend three printed words. '
                 'Teacher records both skills and support.']],
      'prior': 'Sound positions and blending are separate: hat /h/ /æ/ /t/; red /r/ /e/ /d/; cap /k/ /æ/ /p/. '
               'Use stop /s/ /t/ /ɒ/ /p/ for optional blending, not a three-position check.',
      'diff': 'Support: Keep a counter for each sound and one picture prompt. Extend: Blend stop with two '
              'separate starting sounds.',
      'materials': 'Three picture/word cards, three-position sound strips, counters and one optional '
                   'four-sound card.',
      'closure': '1. Teacher: Say one familiar word slowly and ask for its medial sound.\n'
                 '2. Pupils: Say the medial sound and blend the whole word.',
      'titles': ['Activity 1 — Sound positions', 'Activity 2 — Blend printed words'],
      'objectives': 'Pupils identify first, medial and final sounds in three CVC words and blend three printed '
                    'CVC words.',
      'criteria': 'All three sound positions accurately identified in three words; three printed words '
                  'blended.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 74: {'pin': '9d28eb849ecd3b2712b34c138908fd4f2b844939d10515e2090598303576c7e0',
      'steps': [['1. Teacher uses one picture to model look–cover–write–check, then turns a row of the '
                 'two-idea plan into a sentence.',
                 '2. Pupils practise spelling the four words and note two item-and-colour ideas in their '
                 'plan.'],
                ['1. Teacher provides two sentence frames and shows how to use the plan when checking a draft.',
                 '2. Pupils write two draft sentences, check spelling and revise both for their final copy.'],
                ['1. Teacher covers the practice word bank and gives four picture-guided spelling gaps. Checks '
                 'the plan, draft and final sentences separately.',
                 '2. Pupils submit four spellings and both versions of the two sentences. Teacher notes four '
                 'spelling results and checks the two written ideas.']],
      'prior': 'Original outfit: red hat, blue shirt, black shoes and white socks. Word bank: hat, shirt, '
               'shoes, socks. Plan two ideas using item plus colour; frames: ‘I have a ___ ___.’ ‘My ___ are '
               '___.’',
      'diff': 'Support: Offer a model plan and a frame at rehearsal. Extend: Add one more clothing detail '
              'after checking the first two.',
      'materials': 'One picture, four clothing word cards, two-row plan, draft/final writing sheet.',
      'closure': '1. Teacher: Display one anonymous sentence and ask what changed from the draft.\n'
                 '2. Pupils: Share one checked spelling or revise one word.',
      'titles': ['Activity 1 — Plan clothing sentences', 'Activity 2 — Draft and revise'],
      'objectives': 'Pupils spell four familiar clothing words in guided writing and plan, draft and revise '
                    'two simple clothing sentences.',
      'criteria': 'Four accurate guided spellings plus a two-idea plan and two written sentences shown in '
                  'draft and final form.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 75: {'pin': 'f3be3e137b5b38a0dc341567afc8758f87a4ac504404b7c56421818e25eb8242',
      'steps': [['1. Teacher performs the model with a beat and shows how to substitute an item or action '
                 'without losing meaning.',
                 '2. Pupils choose a beat and try one new line, describing the item shown on a card.'],
                ['1. Teacher sets a partner rehearsal for four lines and separate description prompts, '
                 'modelling a complete phrase such as ‘a bright red hat’.',
                 '2. Pupils compose four lines, rehearse with a partner and describe two distinct clothing '
                 'objects before swapping roles.'],
                ['1. Teacher hears the four-line performance and then asks for two independent object '
                 'descriptions without a complete phrase to copy.',
                 '2. Pupils perform their own chant and give two intelligible descriptions. Teacher judges '
                 'creative meaning and descriptions separately.']],
      'prior': 'Original model lines: ‘Red hat, blue hat, on my head. / White socks, black socks, by my bed.’ '
               'Action words: wear, pick up, pull on; clothes and colours may be changed for four new lines.',
      'diff': 'Support: Offer repeated chant stems and pictures. Extend: Change a line’s rhythm or add a new '
              'describing word.',
      'materials': 'Original chant model, clothing/adjective cards, two spoken-description prompts.',
      'closure': '1. Teacher: Invite one pupil to share a new chant line.\n'
                 '2. Pupils: Name the pictured object and say one feature.',
      'titles': ['Activity 1 — Start a chant', 'Activity 2 — Compose and describe'],
      'objectives': 'Pupils create and perform a four-line clothing chant and give two suitable descriptions '
                    'of clothing objects.',
      'criteria': 'Four original, meaningful chant lines performed intelligibly and two appropriate object '
                  'descriptions.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 76: {'pin': '0c3f423a35aae52c2ddc75fb67f970ae15cc4b103c21f910f6783a4c8be18d14',
      'steps': [['1. Teacher models rereading the jacket sentence and underlining its item/colour pair to '
                 'locate a detail.',
                 '2. Pupils reread the trousers phrase and point to the colour that answers a practice '
                 'question.'],
                ['1. Teacher asks about weather, jacket, trousers, shoes and the brother’s hat. Models reading '
                 'past buckle to understand what he wears.',
                 '2. Pupils reread two phrases for their answers and mark the unfamiliar word they could skip '
                 'without losing the meaning.'],
                ['1. Teacher checks four of five correct details, two useful rereads and whether pupils '
                 'retained the final sentence meaning without defining buckle.',
                 '2. Pupils submit the answers and mark their strategy evidence. Teacher notes both '
                 'comprehension and strategy use.']],
      'prior': 'Original text: ‘It is cold today. Hana puts on her purple jacket and grey trousers. She wears '
               'warm socks and black shoes. Her brother wears a green hat with a buckle.’ When asked what he '
               'wears, the unfamiliar word buckle can be passed over.',
      'diff': 'Support: Reveal one sentence at a time and offer a search clue. Extend: Write a new question '
              'answered explicitly in the text.',
      'materials': 'Original Hana passage, five written detail prompts and two rereading slips.',
      'closure': '1. Teacher: Ask which phrase they reread to find an answer.\n'
                 '2. Pupils: Point to the phrase and name the relevant detail.',
      'titles': ['Activity 1 — Reread for detail', 'Activity 2 — Read past an unfamiliar word'],
      'objectives': 'Pupils identify four of five details, reread two printed phrases and pass over one '
                    'nonessential unfamiliar word.',
      'criteria': 'Four correct details; two useful rereads; one unfamiliar word skipped while keeping the '
                  'sentence meaning.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 77: {'pin': '1945e4b7a239f1184a9e2173e94569e7dfc748f48d3f41a5866daf84497173a5',
      'steps': [['1. Teacher models asking a personal question in role and turning the answer into a '
                 'description of a pictured item.',
                 '2. Pupils practise one question and choose an adjective and noun for one picture.'],
                ['1. Teacher gives partners different outfit cards and asks them to find out information '
                 'before showing their card.',
                 '2. Each pupil asks two genuine questions and writes two short descriptions about the objects '
                 'discussed.'],
                ['1. Teacher listens for two clear personal questions and checks two independently written '
                 'clothing descriptions.',
                 '2. Pupils ask both questions and submit both description slips. Teacher records oral and '
                 'written evidence separately.']],
      'prior': 'Original outfits: A red shirt, blue shorts, white shoes; B yellow dress, green hat, black '
               'shoes. Questions: ‘Are you wearing a red shirt?’ ‘What colour are your shoes?’ Models: ‘The '
               'shirt is red.’ ‘The shoes are white.’',
      'diff': 'Support: Offer a picture and question stem. Extend: Ask one follow-up and describe a feature '
              'not mentioned in the model.',
      'materials': 'Two original outfit cards, two interview prompts and two description slips.',
      'closure': '1. Teacher: Ask which question helped learners find an outfit detail.\n'
                 '2. Pupils: Read one description or repeat the question.',
      'titles': ['Activity 1 — Ask a personal question', 'Activity 2 — Write object descriptions'],
      'objectives': 'Pupils ask two personal questions in a role and write two short object descriptions.',
      'criteria': 'Two clear oral questions that seek personal information and two intelligible written '
                  'clothing descriptions.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 78: {'pin': '70fdfdd884f4243408b7263b84dc6ea6fff11282ec6b6372ae470da8117a59ad',
      'steps': [['1. Teacher shows the three materials and models one object phrase, such as ‘a woollen '
                 'jumper’.',
                 '2. Pupils pick a matching picture and say one word describing the item or material.'],
                ['1. Teacher gives two short messages while pointing or gesturing without naming the answer. '
                 'Partners then deliver a fresh message with one visible clue.',
                 '2. Pupils choose the intended item twice using the cue and take turns saying two clothing '
                 'descriptions.'],
                ['1. Teacher observes two accurate clue-based interpretations, then asks each pupil to '
                 'describe two pictured material objects.',
                 '2. Pupils match both messages and give two suitable descriptions. Teacher records listening '
                 'and speaking separately.']],
      'prior': 'Original material cards: cotton T-shirt, woollen jumper, leather shoe. Ambiguous spoken '
               'examples: ‘Choose the one I mean’ while pointing to a T-shirt; ‘This will keep me warm’ while '
               'wrapping arms and pointing to the jumper.',
      'diff': 'Support: Limit practice to two pictures and show a clear pointing cue. Extend: Interpret a new '
              'cue and explain what the clue contributed.',
      'materials': 'Three clothing/material cards or safe fabric swatches, two gesture cue cards and two '
                   'description prompts.',
      'closure': '1. Teacher: Show a fabric picture and ask how the clue helped.\n'
                 '2. Pupils: Say which object it represented and give one description.',
      'titles': ['Activity 1 — Describe materials', 'Activity 2 — Listen with visual clues'],
      'objectives': 'Pupils understand two spoken messages by using visual clues and give two suitable oral '
                    'descriptions of material objects.',
      'criteria': 'Two accurate message choices using visual clues and two intelligible clothing/material '
                  'phrases.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 79: {'pin': 'b9230f8bd2fa68e8588513bee47a60cc97f8d22532b6be1b9863ad9115862db5',
      'steps': [['1. Teacher guides the p.91 material-property comparison and models one description, such as '
                 '‘The woollen socks are warm’.',
                 '2. Pupils associate each material with the pictured example and practise spelling the four '
                 'selected clothing labels.'],
                ['1. Teacher sets up the materials poster and gives space for four labels. Shows how to write '
                 'one without copying the source sentence.',
                 '2. Pupils place four pictures, write the labels in guided gaps and describe two poster '
                 'objects to a classmate.'],
                ['1. Teacher covers the word bank and checks four guided spellings; listens to two independent '
                 'descriptions using the poster as visual support.',
                 '2. Pupils submit the labels and give two intelligible descriptions. Teacher records writing '
                 'and speaking separately.']],
      'prior': 'Super Minds 1 SB p.91 Activity 1 compares properties of wool, leather and cotton; Activity 2 '
               'is a materials poster. Use the page in class. Original poster labels to spell: shirt, socks, '
               'shoes, jacket.',
      'diff': 'Support: Match material pictures before writing, with a first-letter cue in practice. Extend: '
              'Compare two materials with a full phrase.',
      'materials': 'SB p.91 Activities 1–2, original clothing pictures, small poster sheet and safe material '
                   'samples or pictures.',
      'opening': '1. Teacher: Show the three material pictures from SB p.91 and ask what learners notice.\n'
                 '2. Pupils: Point to a familiar material and predict an object made from it.',
      'closure': '1. Teacher: Show a p.91 property example and invite a poster description.\n'
                 '2. Pupils: Describe one material or name a checked spelling.',
      'titles': ['Activity 1 — Explore material properties', 'Activity 2 — Create a materials poster']},
 80: {'pin': 'dcba595fac66ca818adf2b30ab9e87c1180397218d9e97c51b1a6279ae9fea3a',
      'steps': [['1. Teacher performs the original model, tapping the beat and showing how to change an '
                 'item/action pair while retaining a meaningful line.',
                 '2. Pupils notice the rhythm and try two describing phrases using pictures.'],
                ['1. Teacher invites pairs to write four new lines for a represented activity, such as going '
                 'to school, then model one useful delivery pause.',
                 '2. Pupils create and rehearse their chant and describe two different clothing objects aloud '
                 'before changing roles.'],
                ['1. Teacher hears the four new lines and asks each learner for two separate descriptions, '
                 'recording each outcome independently.',
                 '2. Pupils perform their four-line chant and give two clear descriptions without reciting the '
                 'example as their answer.']],
      'prior': 'Original model chant: ‘Blue jacket, red hat, ready to go! / Cotton shirt, warm socks, put on a '
               'show! / Black shoes, green dress, colours so bright! / We get dressed and feel just right!’ '
               'Adapt item/action pairs, not only colours.',
      'diff': 'Support: Use repeated line starts and picture cards. Extend: Vary one rhythm and explain a '
              'suitable clothing choice.',
      'materials': 'Original chant, outfit pictures, action cards and a simple four-line planning strip.',
      'closure': '1. Teacher: Invite a quiet repeat of one original line with a beat.\n'
                 '2. Pupils: Name the item and share one suitable describing word.',
      'titles': ['Activity 1 — Notice chant rhythm', 'Activity 2 — Create and rehearse']},
 81: {'pin': 'cb86ed3029b79fd5507be5bc0fca9b1e97a393c3969df4d278096c9156c26d8e',
      'steps': [['1. Teacher introduces the pictures and models a spoken message whose meaning depends on a '
                 'gesture.',
                 '2. Pupils watch, listen and choose the item. They show which gesture made sense of the '
                 'message.'],
                ['1. Teacher swaps the ordering and chooses fresh visual messages. Partners then deliver a '
                 'clue without saying the name of the item.',
                 '2. Pupils interpret two messages, then describe two pictured clothing objects with a colour '
                 'or visible feature.'],
                ['1. Teacher presents two supported spoken messages without naming their targets, then listens '
                 'to two independent descriptions.',
                 '2. Pupils choose both meanings and give two relevant phrases. Teacher records visual '
                 'listening and speaking separately.']],
      'prior': 'Original sports-day pictures: blue jacket, white trainers, black shorts. Spoken cues: ‘I need '
               'this outside’ while miming putting on a jacket; ‘Show me these’ while pointing to shoes '
               'without overly naming the item.',
      'diff': 'Support: Use two high-contrast pictures during rehearsal. Extend: Lead an original visual clue '
              'for a classmate to interpret.',
      'materials': 'Three sports-day outfit pictures, teacher gesture cards and a spoken description strip.',
      'closure': '1. Teacher: Ask learners which gesture helped them understand a sports-day message.\n'
                 '2. Pupils: Show the gesture or explain the item it indicated.',
      'titles': ['Activity 1 — Listen and watch', 'Activity 2 — Interpret and describe']},
 82: {'pin': 'e7649e0663e52155fb555407ef41fb474cb3fcc91edc6e07607547eee656073e',
      'steps': [['1. Teacher models introducing self and a partner to the class, then describes one pictured '
                 'item.',
                 '2. Pupils rehearse both fixed phrases with chosen names and try one garment description.'],
                ['1. Teacher gives small groups preparation time to select three objects and practise clear '
                 'descriptions without reading one whole script.',
                 '2. Pupils present to a small audience. Each introduces themself and their partner before '
                 'describing three objects.'],
                ['1. Teacher listens for both fixed phrases and three intelligible descriptions, noting which '
                 'cues were still needed.',
                 '2. Each pupil gives both introductions and three descriptions. Peers identify one item from '
                 'the presentation.']],
      'prior': 'Original outfits: A red shirt, blue shorts, white shoes; B yellow dress, green hat, black '
               'shoes. Fixed introduction: ‘Hello, I’m ____. This is ____, my partner.’ Use a chosen or '
               'imaginary name.',
      'diff': 'Support: Keep the two introduction starters visible and use adjective pictures. Extend: Add one '
              'visible feature to a description without a cue.',
      'materials': 'Two original outfit cards, simple drawing/poster sheet and a fixed-introduction cue.',
      'closure': '1. Teacher: Ask the audience to identify an object mentioned in a presentation.\n'
                 '2. Pupils: Name the object or repeat the introduction cue.',
      'titles': ['Activity 1 — Model an introduction', 'Activity 2 — Present clothing objects'],
      'objectives': 'Pupils introduce themselves and a partner using fixed phrases, and describe three '
                    'pictured clothing objects to a small audience.',
      'criteria': 'One intelligible self-introduction, one introduction of a partner and three descriptions of '
                  'different objects.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 83: {'pin': 'ce80e5841afcee9fc528ef34cd4a74d8ca7bf1611ee4eccec2da4ccfafe9ce02',
      'steps': [['1. Teacher models scanning for one stated detail in a complete printed sentence and '
                 'underlines its evidence.',
                 '2. Pupils practise reading one printed clue and selecting a picture, without a spoken answer '
                 'from the teacher.'],
                ['1. Teacher gives five text-detail prompts: destination, shirt, skirt, shoes and reason for '
                 'the raincoat. Runs a separate printed clue game.',
                 '2. Pupils find five answers in the passage, then in pairs read two clue sentences and choose '
                 'a picture for each.'],
                ['1. Teacher checks at least four text-supported answers and watches each pupil read and act '
                 'on a game clue independently.',
                 '2. Pupils mark evidence for their answers and complete the sentence-level game. Teacher '
                 'records the two reading outcomes separately.']],
      'prior': 'Original text: ‘Lina is ready for school. She wears a white shirt and a blue skirt. Her shoes '
               'are black. It is raining, so she takes a yellow raincoat.’ Original game clues: ‘It is blue '
               'and she wears it to school’; ‘It keeps Lina dry.’',
      'diff': 'Support: Highlight one search word and use two game choices. Extend: Write an original clue '
              'that a classmate can solve.',
      'materials': 'Original Lina passage, five printed questions, two or more printed game clues and outfit '
                   'picture cards.',
      'closure': '1. Teacher: Ask which written detail helped solve a game clue.\n'
                 '2. Pupils: Point to a word or read a phrase that helped.',
      'titles': ['Activity 1 — Read for specific details', 'Activity 2 — Play the printed clue game'],
      'objectives': 'Pupils locate at least four of five explicit text details and read printed sentence clues '
                    'in a short game.',
      'criteria': 'Four text details supported by a phrase; at least one clue read and accurately matched in '
                  'the printed game.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 84: {'pin': '2b3bc958c04fc72b288b9065dd6fe9fe1d1973a1efd0eb22fca0419c46db6ecd',
      'steps': [['1. Teacher models spelling one word in context, then models silently reading one printed '
                 'clue and selecting its picture.',
                 '2. Pupils practise writing the four clothing words, then try the first clue using pictures '
                 'without hearing its answer.'],
                ['1. Teacher gives partners printed clues for a short game; both pupils read each other’s '
                 'clues before swapping cards.',
                 '2. Pupils match or answer two sentence clues, then write four target words in picture-guided '
                 'sentence gaps.'],
                ['1. Teacher covers the word bank and checks the four spellings. Separately checks how each '
                 'pupil read and answered the sentence game.',
                 '2. Pupils submit four spellings and complete a partner’s game. Teacher records reading and '
                 'spelling outcomes separately.']],
      'prior': 'Original outfit: green shirt, blue trousers, black shoes and red hat. Spelling check: shirt, '
               'trousers, shoes, hat. Game examples: ‘You wear it on your head’; ‘You wear them on your feet.’',
      'diff': 'Support: Offer two picture options and a first-letter cue during practice. Extend: Write a new '
              'clue about trousers or a shirt.',
      'materials': 'Original outfit picture, four writing gaps, two printed clue cards per pair and answer '
                   'pictures.',
      'closure': '1. Teacher: Ask learners to read one clue again without naming the answer.\n'
                 '2. Pupils: Point to the matching picture and spell one familiar word.',
      'titles': ['Activity 1 — Spell clothing words', 'Activity 2 — Read a partner’s clues'],
      'objectives': 'Pupils spell four clothing words in guided writing and read two printed clues in a '
                    'partner game.',
      'criteria': 'Four target words spelled correctly and both printed clues read and matched to clothing '
                  'items.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'}})

_Y2_EDITORIAL.update({85: {'pin': 'd5e001f76113acc9ba0f695f920ecc6153639c6743d14b84858dd5b20b351ec7',
      'steps': [['1. Teacher reads the verse with a steady beat and models pausing at the end of a line. '
                 'Describes one depicted garment using a visible feature.',
                 '2. Pupils echo the lines and identify two clothing pictures linked to the words.'],
                ['1. Teacher gives partners time to rehearse and asks them to choose two different pictured '
                 'items to describe.',
                 '2. Pupils perform three lines with intelligible sounds and rhythm, then give two descriptive '
                 'phrases to a partner.'],
                ['1. Teacher hears three lines and asks for two separate object descriptions without reading a '
                 'model to the learner.',
                 '2. Pupils perform and describe both items. Teacher records verse and speaking separately.']],
      'prior': 'Original verse: ‘On a windy day, I go to town. / My bright blue coat keeps the cold wind down. '
               '/ Soft green socks go on my feet. / My yellow scarf feels warm and neat.’ Check any three '
               'lines.',
      'diff': 'Support: Use a line strip and a picture cue. Extend: Vary one describing word while keeping the '
              'rhythm.',
      'materials': 'Original four-line verse, clothing picture cards and a simple rhythm cue.',
      'titles': ['Activity 1 — Read the rhyme with a beat', 'Activity 2 — Rehearse and describe']},
 86: {'pin': '462ba0c57aa1da5b33b2eaed328efa8cb23dcbbb4b53943aeff72c5768c7145f',
      'steps': [['1. Teacher previews the scene pictures and acts out one practice classroom direction, '
                 'leaving the story sequence unshown.',
                 '2. Pupils point to the character and follow the practice direction.'],
                ['1. Teacher plays the p.92 story or reads the original fallback. Asks five prompts: which '
                 'insect, one landing place, what the boy tries, what he opens and where the insect goes.',
                 '2. Pupils order or point to events as they listen, then select four of five answers. '
                 'Partners briefly discuss one clue.'],
                ['1. Teacher checks narrative understanding separately from two new spoken classroom '
                 'directions, ‘Point to the window’ and ‘Put your pencil on the book’.',
                 '2. Pupils show their story answers and perform both directions without a model. Teacher '
                 'records the two outcomes separately.']],
      'prior': 'SB p.92 Activity 1: six-picture listen-and-act fly scene; Activity 2: written sequencing; '
               'Activity 3: partner commands. Original fallback, not a transcript: A fly lands on a boy’s '
               'jeans, then on his nose. He tries to catch it. He opens the window and lets it go outside.',
      'diff': 'Support: Replay the full relevant sentence and provide two pictures. Extend: Retell one event '
              'or give a partner a direction.',
      'materials': 'SB p.92 Activities 1–3, six numbered picture spaces and two original classroom command '
                   'cards.',
      'opening': '1. Teacher: Show one picture from the fly story and ask what the boy notices.\n'
                 '2. Pupils: Point to the fly and predict where it might go.',
      'titles': ['Activity 1 — Make sense of the fly story', 'Activity 2 — Order events and follow directions'],
      'objectives': 'Pupils show understanding of a short supported fly narrative and follow two spoken '
                    'classroom instructions.',
      'criteria': 'At least four of five correct narrative answers and both classroom directions carried out.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 87: {'pin': '5acac313e1b2b2edbd2f20f1f2acb08f0468b53d4ccaa2fffe2764ce39a10222',
      'steps': [['1. Teacher shows one p.93 clothing picture and demonstrates finding its entry by picture or '
                 'alphabetical heading, then choosing a category.',
                 '2. Pupils practise finding an entry and say where in the dictionary they found it.'],
                ['1. Teacher asks pupils to find four words and keep the room quiet while they compare '
                 'entries. Models one clear spoken description.',
                 '2. Pupils look up, list and categorise four clothing words, then describe two pictured '
                 'objects to a partner.'],
                ['1. Teacher checks the four entries, asks pupils to demonstrate one actual lookup and listens '
                 'to two independent descriptions.',
                 '2. Pupils submit their sorted list and give two relevant spoken phrases. Teacher records '
                 'dictionary and speaking evidence separately.']],
      'prior': 'SB p.93 is The dressing game. Use its pictures as context for a separate, original '
               'picture-dictionary lookup. Example entries: head—hat/cap, body—shirt/jacket, feet—socks/shoes.',
      'diff': 'Support: Tab the three categories and use a small picture index. Extend: Find a fifth word and '
              'justify its category.',
      'materials': 'SB p.93 clothing pictures, picture dictionary or an original tabbed mini-dictionary, '
                   'category strips.',
      'closure': '1. Teacher: Ask for one word from each selected dictionary category.\n'
                 '2. Pupils: Name a located word and point to where they found it.',
      'titles': ['Activity 1 — Find a pictured dictionary word', 'Activity 2 — Look up and classify clothing']},
 88: {'pin': '9970cd2d33514b15bbd4d33f2fd1c7ccc74deeadbdaf04da6c0b879a911d72ea',
      'steps': [['1. Teacher uses p.94 pictures to identify body parts and models a safe three-action sequence '
                 'at a comfortable pace.',
                 '2. Pupils point to the body parts and rehearse the three commands in order.'],
                ['1. Teacher asks pairs to give and follow a new sequence using the body prompts, and models '
                 'listening for a number in a complete sentence.',
                 '2. Pupils give one three-step sequence and follow another, then listen to two sentences '
                 'about the robot’s arms and fingers.'],
                ['1. Teacher hears each learner’s three ordered spoken commands and reads the two full '
                 'sentences separately, with picture support.',
                 '2. Pupils give the sequence and choose two and ten for the listening details. Teacher '
                 'records sequence and listening separately.']],
      'prior': 'SB p.94 introduces head, arm, fingers, hand, knee, leg, toes and foot. The book also has a '
               'chant. Original robot commands: touch your head; raise your arms; bend your knees. Original '
               'details: two arms, ten fingers.',
      'diff': 'Support: Use first/next/finally icons and offer a seated option. Extend: Make a new sequence '
              'from three different safe actions.',
      'materials': 'SB p.94 pictures, three command icons and separate listening-detail choices.',
      'titles': ['Activity 1 — Hear and model body actions', 'Activity 2 — Give a robot command sequence']},
 89: {'pin': 'a8bf4865e2f687cf7701401437f32f49be55221c6a4fc4d5bbc3e14d80b45fe0',
      'steps': [['1. Teacher contrasts an ability with something the robot cannot do, then models finding the '
                 'main point of a full printed sentence.',
                 '2. Pupils read one practice strip and choose the picture giving its main idea.'],
                ['1. Teacher gives the two printed strips and asks pupils to choose gist pictures before '
                 'modelling three written ability statements.',
                 '2. Pupils identify both main ideas and write three sentences, including at least one can and '
                 'one can’t statement.'],
                ['1. Teacher checks three intelligible ability sentences and two distinct reading choices, '
                 'asking learners to point to supporting words.',
                 '2. Pupils submit the three sentences and both answers. Teacher records expression of ability '
                 'and reading gist separately.']],
      'prior': 'SB p.95 models can/can’t in ability sentences and concludes with a sentence-making activity. '
               'Original robot examples: ‘The robot can jump and run’; ‘The robot can’t fly or swim’. Use can '
               'and can’t to express the intended meaning.',
      'diff': 'Support: Offer picture verbs and two sentence stems. Extend: Write a contrast about a second '
              'robot.',
      'materials': 'SB p.95, two original printed reading strips, ability picture cards and exercise books.',
      'titles': ['Activity 1 — Read an ability sentence', 'Activity 2 — Write what a robot can do']},
 90: {'pin': 'e6f94ba409c8814e04de108ad46c2b4268c1eeeac9fd9fd9af71d4e84e64d2ef',
      'steps': [['1. Teacher performs the model and shows how replacing an action changes meaning while '
                 'keeping the beat.',
                 '2. Pupils try a new line and choose safe actions their robot could do.'],
                ['1. Teacher gives groups time to make four lines; models a separate three-command sequence '
                 'using first, next and finally.',
                 '2. Pupils create and rehearse a new chant, then take turns speaking three separate actions '
                 'in a logical order.'],
                ['1. Teacher hears each four-line chant and then listens to an independently given three-step '
                 'command sequence.',
                 '2. Pupils perform four original lines and give three intelligible ordered actions. Teacher '
                 'scores both skills separately.']],
      'prior': 'Original model: ‘Robot, robot, turn around! / Robot, robot, touch the ground!’ Change both '
               'action and rhythm to make a four-line chant. Separate command example: wave, clap, point to '
               'your toes.',
      'diff': 'Support: Use repeated line starters, icons and a seated demonstration. Extend: Add a response '
              'line for a second robot.',
      'materials': 'Two model lines, robot and action pictures, a four-line strip and a separate three-step '
                   'command strip.',
      'titles': ['Activity 1 — Try a new chant line', 'Activity 2 — Create and sequence']},
 91: {'pin': 'fbc9b425a649a1ae40b50b0d1091f2945a9fbc42783dfeac52e2b65c1ba7ac13',
      'steps': [['1. Teacher contrasts two visible robot features and models listening to a full sentence '
                 'before choosing A or B.',
                 '2. Pupils choose a picture for one practice sentence and describe one visible feature.'],
                ['1. Teacher reads five complete clue sentences in varied order, without showing their '
                 'wording. Gives partners two fresh speaking prompts.',
                 '2. Pupils choose a robot for each clue, then practise describing two different parts using '
                 'size, colour, shape or number.'],
                ['1. Teacher checks four of five choices and separately listens to two intelligible '
                 'descriptions of visual robot features.',
                 '2. Pupils submit listening choices and describe two parts. Teacher notes both results and '
                 'any prompting.']],
      'prior': 'Original Robot A: square head, two blue eyes, long arms, short legs, red body. Robot B: round '
               'head, one green eye, short arms, long legs, yellow body. Five cues: square head, one green '
               'eye, long arms, yellow body, short legs.',
      'diff': 'Support: Use two uncluttered pictures and repeat one whole clue. Extend: Give a peer a '
              'two-detail clue.',
      'materials': 'Two original robot pictures, five listening-choice rows and two speaking cue cards.',
      'titles': ['Activity 1 — Notice two robots', 'Activity 2 — Listen to details and describe'],
      'objectives': 'Pupils identify four of five spoken robot details and describe two pictured robot parts '
                    'orally.',
      'criteria': 'At least four accurate listening choices and two intelligible descriptions.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 92: {'pin': 'fc7a0eea66b3298aeab943bb48596dcefd45a4cf54ecc287c1c52a030287f043',
      'steps': [['1. Teacher models one ability question and an appropriate yes/no reply, using can and can’t.',
                 '2. Pupils select one action and practise both roles with a visible card.'],
                ['1. Teacher gives each pupil a hidden action card and asks partners to exchange three '
                 'questions and replies before revealing their cards.',
                 '2. Pupils ask and answer three ability questions in turn, then listen to two new supported '
                 'statements about robots A and B.'],
                ['1. Teacher observes three two-way exchanges per learner and checks the two listening-details '
                 'from the full sentences.',
                 '2. Pupils ask and answer three questions and identify dance and jump for the correct robots. '
                 'Teacher records both skills.']],
      'prior': 'Original cards: A can dance, clap and spin; B can jump, wave and walk. Models: ‘Can your robot '
               'dance?’ ‘Yes, it can.’ ‘Can it swim?’ ‘No, it can’t.’ Separate listening details: A can dance; '
               'B can jump.',
      'diff': 'Support: Give a can-question starter and action icons. Extend: Ask a question without a printed '
              'prompt.',
      'materials': 'Two original robot-action cards, three interview prompts and two listening-choice rows.',
      'titles': ['Activity 1 — Ask about abilities', 'Activity 2 — Exchange robot information'],
      'objectives': 'Pupils ask and answer three ability questions and identify two details from supported '
                    'spoken sentences.',
      'criteria': 'Three understandable two-way ability exchanges and two correct listening-detail responses.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 93: {'pin': '349fdba3b8f1bbec60978a825754b990dbea6129a0ca50e8cb2b2726c8e7ba66',
      'steps': [['1. Teacher models slowly blending hat and placing a counter for each spoken sound when '
                 'segmenting it.',
                 '2. Pupils blend and segment a practice word without naming letters.'],
                ['1. Teacher introduces leg, can and step; demonstrates keeping /s/ and /t/ separate before '
                 'the vowel.',
                 '2. Pupils blend the four printed words and segment the same spoken words using counters.'],
                ['1. Teacher shows the four printed cards for blending, then hides the print and says the '
                 'words in a different order for segmenting.',
                 '2. Pupils read four blends and say four sound sequences. Teacher records blending and '
                 'segmentation separately.']],
      'prior': 'Original sound cards: hat /h/ /æ/ /t/; leg /l/ /e/ /ɡ/; can /k/ /æ/ /n/; step /s/ /t/ /e/ /p/. '
               'Use one counter per phoneme, including the two separate sounds at the start of step.',
      'diff': 'Support: Move counters one by one and use a finger sweep. Extend: Blend a fresh CCVC word such '
              'as stop.',
      'materials': 'Four original picture/word cards, three- and four-box strips and counters.',
      'titles': ['Activity 1 — Model blending and segmenting', 'Activity 2 — Blend and segment four words']},
 94: {'pin': '9cd3917086208bb5ea03f16d75bf82e112ff41c0c38465a380235ead2f052890',
      'steps': [['1. Teacher models writing a short instruction with an action verb and reading a partner’s '
                 'printed card before performing it.',
                 '2. Pupils read one practice card and mime its action; identify a clear starting verb.'],
                ['1. Teacher gives three action prompts and organises a card exchange, asking pupils not to '
                 'read the card aloud for their partner.',
                 '2. Pupils write three original simple instructions, exchange them, then independently read '
                 'and perform two received cards.'],
                ['1. Teacher checks whether all three messages are understandable and observes that both '
                 'actions follow the written clues.',
                 '2. Pupils submit their instructions and demonstrate two read actions. Teacher records '
                 'writing and game reading separately.']],
      'prior': 'Original action cards: touch your head, raise your arms, turn around, clap your hands. Game: '
               'silently read a partner’s card and perform the action; use safe seated choices if needed.',
      'diff': 'Support: Use verb cards and allow gestures while seated. Extend: Write an instruction with one '
              'extra action or body detail.',
      'materials': 'Original robot action cards, writing slips, exercise books and safe space for a short '
                   'game.',
      'titles': ['Activity 1 — Write action cards', 'Activity 2 — Read and play the action game']},
 95: {'pin': '05bc9dbf4190c8bbed95b83b895801209d54ec2bac24ad32c2a772edf2de9065',
      'steps': [['1. Teacher taps a new beat, models changing a design detail and gives an example of a '
                 'descriptive phrase outside the chant.',
                 '2. Pupils pick two features for their imagined robot and try a new rhythm or line.'],
                ['1. Teacher helps pairs plan four lines using their own colours, numbers or actions, then '
                 'sets up a short design-description exchange.',
                 '2. Pupils compose and rehearse their four lines and practise two standalone descriptions of '
                 'the pictured robot.'],
                ['1. Teacher hears each learner’s original four-line contribution and two independent spoken '
                 'descriptions, not merely repeated chant lines.',
                 '2. Pupils deliver the chant and describe two robot features. Teacher separates creative and '
                 'spoken-description evidence.']],
      'prior': 'Original two-line model: ‘One round eye goes blink, blink, blink. / Two silver hands go clink, '
               'clink, clink.’ Use four new lines about a robot design, plus two separately phrased '
               'robot-feature descriptions.',
      'diff': 'Support: Use line starters and contrasting picture choices. Extend: Add a steady '
              'call-and-response line for an audience.',
      'materials': 'Original model, robot-building cards and a four-line chant strip.',
      'titles': ['Activity 1 — Give rhythm to a design', 'Activity 2 — Compose and describe a robot']},
 96: {'pin': 'dcc645737f6191fa0f8589ec6fa54f9d260ea9decc890ea0836f95f955f12e08',
      'steps': [['1. Teacher introduces the p.96 animal pictures and models a can-question with a full answer. '
                 'Plays/sings the course song where available.',
                 '2. Pupils listen, point to a matching animal and practise one question with a relevant '
                 'reply.'],
                ['1. Teacher reads five original action sentences in mixed order with p.96 picture support; '
                 'then forms pairs to ask about two animal abilities.',
                 '2. Pupils match five details and take turns asking and answering two ability questions about '
                 'the pictured animals.'],
                ['1. Teacher checks four of five listening matches and observes each pupil asking and '
                 'answering two intelligible questions.',
                 '2. Pupils submit picture choices and take both roles in two exchanges. Teacher records '
                 'listening and oral results separately.']],
      'prior': 'SB p.96 features an animal-ability song and asks pupils to say what the animals can do. '
               'Original listening prompts: bird sings; dolphin swims; kangaroo jumps high; cheetah runs; '
               'ladybird crawls. Use the p.96 pictures, not a robot body quiz.',
      'diff': 'Support: Present two pictures and use a can-question starter. Extend: Include one negative '
              'answer that matches the picture.',
      'materials': 'SB p.96 Activities 1–2, five animal/action pictures and two oral question prompts.',
      'opening': '1. Teacher: Show the animal pictures on SB p.96 and invite pupils to name one animal.\n'
                 '2. Pupils: Point to one animal and predict what it can do.',
      'closure': '1. Teacher: Ask which pictured animal can do a named action.\n'
                 '2. Pupils: Choose an animal and say one sentence about its ability.',
      'titles': ['Activity 1 — Listen to animal abilities',
                 'Activity 2 — Match details and exchange questions'],
      'objectives': 'Pupils find four of five details about animal abilities in supported spoken sentences and '
                    'take both roles in two ability exchanges.',
      'criteria': 'At least four correct listening matches and two intelligible questions with two relevant '
                  'replies.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'}})

_Y2_EDITORIAL.update({97: {'pin': 'e6d5a34e7700775d031fda7a5e304e614e10e9041249a71699f721b347306148',
      'steps': [['1. Teacher models one actual ability question and a true yes/no answer, using the action '
                 'game.',
                 '2. Pupils practise one question and one personal answer with an icon prompt.'],
                ['1. Teacher gives each pair three shuffled activity icons and shows how to keep a tick/cross '
                 'survey.',
                 '2. Pupils take turns as interviewer and respondent; mark the answers actually heard.'],
                ['1. Teacher checks three questions and three relevant answers per pupil against the '
                 'criterion.',
                 '2. Pupils change partners and repeat the exchange with new cards without a sentence chart.']],
      'prior': 'Refreshing asking vs answering using SB p.97 ability pictures.',
      'diff': 'Support: show two action icons at a time. Extend: ask about a new activity and add its icon.',
      'materials': 'SB p.97 activity pictures; six ability icons and a three-row survey slip.',
      'opening': 'Mime two actions from p.97 for pupils to guess.',
      'closure': 'Share one answer classmates did not expect.',
      'titles': ['Activity 1 — Interview about abilities', "Activity 2 — Record a partner's answer"],
      'objectives': 'Pupils ask three basic personal ability questions and give three personal ability '
                    'statements.',
      'criteria': 'three clear questions and three relevant personal answers.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 98: {'pin': 'dac709f8fda9dcc264be29b3e766920c33c7c9927d9435d13a09373781d1b4b3',
      'steps': [['1. Teacher models matching an original printed sentence to the picture that shows its whole '
                 'meaning.',
                 '2. Pupils justify the match by pointing to the important phrase, not just the word robot.'],
                ['1. Teacher gives three new sentence cards on building, getting batteries and fixing the '
                 "robot's speech.",
                 '2. Pupils read each sentence and select an idea icon; teacher then puts the printed cards '
                 'away.'],
                ['1. Teacher checks three main ideas and reads two short detail prompts about the batteries '
                 'and who helps.',
                 '2. Pupils show their independent reading choices, then answer the two listening questions '
                 'separately.']],
      'prior': 'Main-idea cards: The friends build a robot together; the robot needs batteries; Misty helps it '
               'speak clearly. Listening prompts: What does the robot need? Who helps it speak?',
      'diff': 'Support: limit choices to two distinct icons. Extend: retell the three events using the icons.',
      'materials': 'SB pp.98–99 picture story; three new summary cards, main-idea icons and two spoken detail '
                   'prompts.',
      'opening': 'Show the robot picture and ask what might go wrong.',
      'closure': 'Put the three main-idea pictures in story order.',
      'titles': ['Activity 1 — Find the main idea', 'Activity 2 — Separate reading and listening clues'],
      'objectives': 'Pupils identify three main ideas from simple printed sentences and two details from '
                    'supported spoken sentences.',
      'criteria': 'three correct sentence main ideas and two correct listening-detail answers.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 99: {'pin': '8d50d355ba776bf1132c1476d2e108f644bb2706f571150dc982e140e725ee46',
      'steps': [['1. Teacher models a true positive and negative ability for a frog, and models asking whether '
                 'it can do something.',
                 '2. Pupils choose one suitable action icon and say a complete statement without copying.'],
                ['1. Teacher gives pupils different familiar animal pictures and cues three true ability '
                 'statements.',
                 '2. Pupils write three statements, hide their cards and use two new questions to guess a '
                 "partner's animal."],
                ["1. Teacher checks three written meanings and hears each pupil's two question-answer "
                 'exchanges.',
                 '2. Pupils hand in independent writing and show the card only after answering the '
                 'questions.']],
      'prior': 'Can and cannot in sentences about familiar animals, not spelling correction.',
      'diff': 'Support: provide can/cannot word cards and a limited set of verbs. Extend: contrast two '
              'animals.',
      'materials': 'Teacher-created picture cards of familiar animals and actions; mini writing slips.',
      'opening': 'Mime an action and have pupils suggest an animal that can do it.',
      'closure': 'Share a true ability a partner guessed correctly.',
      'titles': ['Activity 1 — Write true animal abilities', 'Activity 2 — Guess the animal by asking'],
      'objectives': "Pupils write three short animal ability sentences using can/can't and ask and answer two "
                    'ability questions.',
      'criteria': 'three accurate written ability statements and two clear ability exchanges.',
      'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                    '____________________.'},
 100: {'pin': '80e2d1d7c8ef7846ded9ff7a68c0d70cab98e8b8c08a3a1438a8250123995d44',
       'steps': [['1. Teacher reads a rhyme about a robot waving, turning and clapping, without giving those '
                  'actions as commands.',
                  '2. Pupils choose gestures as the lines are read again and signal their favourite part '
                  'without speaking.'],
                 ['1. Teacher puts the rhyme away. Practise one different command, then give four: point to '
                  'the door, touch the desk, show two fingers and put the pencil down.',
                  '2. Pupils practise waiting for each cue before acting; use seated gestures for space.'],
                 ['1. Teacher records three suitable rhyme responses and at least three of four separately '
                  'given directions.',
                  '2. Pupils respond to the rhyme and the four directions as two distinct checks.']],
       'prior': 'Rhyme: My robot waves to greet a friend. / It turns around and starts again. / It claps in '
                'time and taps its feet. / Then sits down to rest on its seat.',
       'diff': 'Support: rehearse with one icon before scoring. Extend: lead a short, different instruction '
               'sequence.',
       'materials': 'Teacher-created four-line robot rhyme with gestures; four instruction cues and a '
                    'recording grid.',
       'opening': 'Choose safe hand gestures pupils can do at their seats.',
       'closure': 'Repeat a favourite gesture on the final line.',
       'titles': ['Activity 1 — Respond to a robot rhyme', 'Activity 2 — Follow a different set of directions'],
       'objectives': 'Pupils show appreciation of an action rhyme through three non-verbal responses and '
                     'follow four supported classroom instructions.',
       'criteria': 'three appropriate non-verbal responses to the rhyme and at least three of four correct '
                   'instruction responses.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 101: {'pin': '70d98cc82b88b5aff289370cb091f80caf8e2b5a89f6bfaa6a11810a38691c8a',
       'steps': [['1. Teacher uses a practice clue about another robot to model listening for the feature that '
                  'rules out a choice.',
                  '2. Pupils point to the single feature they heard and check against the picture.'],
                 ['1. Teacher reads five complete clue sentences using square head, green eye, long arms, blue '
                  'eyes and round head.',
                  '2. Pupils record A/B privately, then answer which robot has short arms and which has one '
                  'eye.'],
                 ['1. Teacher checks detail key A, B, B, A, B and two answers A, B separately; notes any '
                  'replay or prompt.',
                  '2. Pupils submit five choices and point to the answer to each oral question.']],
       'prior': 'Colour, shape and body parts that distinguish two robots.',
       'diff': 'Support: enlarge visuals and replay a practice clue. Extend: distinguish a fresh clue with two '
               'attributes.',
       'materials': 'Two original robot visuals; A square head, two blue eyes, short arms; B round head, one '
                    'green eye, long arms.',
       'opening': 'Reveal two robots and notice how their pictures differ.',
       'closure': 'Ask pupils to share the feature that helped them decide.',
       'titles': ['Activity 1 — Listen for one identifying detail',
                  'Activity 2 — Choose the robot from spoken clues'],
       'objectives': 'Pupils identify four of five details in supported spoken sentences and understand two '
                     'short supported questions.',
       'criteria': '4/5 accurate choices and two relevant responses.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 102: {'pin': '0c3b864a0452a627277358f563f756f3efcc5511c1fa93e7370013cc344031a7',
       'steps': [['1. Teacher models “Hello, I’m … I’m seven.” Contrast statements with “What is your name?” '
                  'and “What can you do?”',
                  '2. Pupils sort icon prompts and practise introducing themselves using fixed phrases.'],
                 ['1. Teacher sets up rotating paired interviews and a small-group introduction turn.',
                  '2. Pupils interview a partner, then face their group and give their own introduction, not '
                  "the partner's."],
                 ['1. Teacher checks the required introduction phrases and personal questions against the '
                  'criteria, noting prompts.',
                  '2. Each pupil gives the short introduction and asks the questions without reading a full '
                  'script.']],
       'prior': 'Names, ages and personal abilities in spoken introductions and basic questions.',
       'diff': 'Support: display the cue icons in order. Extend: ask a different question about an ability.',
       'materials': 'Name/age/ability cue icons; small interview slips and teacher checklist.',
       'opening': 'Introduce yourself with one personal detail pupils recognise.',
       'closure': 'Invite pupils to say one question that helped them learn about a classmate.',
       'titles': ['Activity 1 — Introduce yourself to a group',
                  'Activity 2 — Build an interview with personal questions'],
       'objectives': 'Each pupil introduces themselves to an audience using fixed phrases and asks a partner '
                     'two basic personal questions.',
       'criteria': 'one clear self-introduction and two appropriate personal questions.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 103: {'pin': 'ba37031bcc3b4731061460b3fbb38fb12d7c8ff5fac41d46234a12904bb41f10',
       'steps': [['1. Teacher says an unscored CVC word, stretches the sounds and models pushing one counter '
                  'for each phoneme.',
                  '2. Pupils rehearse with another practice word and say each sound without relying on print.'],
                 ['1. Teacher says leg, run, can and jump; contrasts the beginning, middle and end in the CVC '
                  'examples.',
                  '2. Pupils segment four words; use three boxes to locate the requested sound in three CVC '
                  'words.'],
                 ['1. Teacher records four independent segmentations and three positions; does not score '
                  'letter names as sounds.',
                  '2. Pupils tap or say each sound aloud and point to the requested position.']],
       'prior': 'Hear and separate phonemes rather than match whole words to pictures.',
       'diff': 'Support: model a different short word with counters. Extend: swap the first sound to form a '
               'new word.',
       'materials': 'Three-box sound strips, counters and teacher word cards: leg, run, can and jump.',
       'opening': 'Tap the separate sounds in a short practice word.',
       'closure': 'Have pupils explain which box represents the final sound.',
       'titles': ['Activity 1 — Hear and segment words', 'Activity 2 — Identify where a sound occurs'],
       'objectives': 'Pupils segment sounds in four familiar words and identify beginning, middle and final '
                     'sounds in three words.',
       'criteria': 'four correctly segmented words and three accurate sound-position identifications.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 104: {'pin': '96a17d354bdff18fab40181a27b2aae92d49d17bbca4d8d5e63ed16a08be106d',
       'steps': [['1. Teacher models spelling an unscored familiar action word from speech and naming its '
                  'first letter.',
                  '2. Pupils practise recalling the letters, then move the model out of view.'],
                 ['1. Teacher runs four action stations; says each target word without showing its spelling.',
                  '2. Pupils write the target word at each station and separately name the shuffled letter '
                  'cards.'],
                 ['1. Teacher scores four independent spellings and four letter names separately, recording '
                  'any cue.',
                  '2. Pupils submit their own spellings and name the letters one at a time.']],
       'prior': 'Action-word spelling and separate naming of alphabet letters.',
       'diff': 'Support: use large cards and a dry-erase board. Extend: spell one more familiar action word.',
       'materials': 'Picture cues for run, jump, clap and dance; letter cards r, j, c and d; writing board.',
       'opening': 'Reveal an action silhouette and ask pupils to say the action.',
       'closure': 'Share one strategy pupils used to remember the spelling.',
       'titles': ['Activity 1 — Name letters and prepare to spell',
                  'Activity 2 — Spell from dictation without copying'],
       'objectives': 'Pupils spell four familiar action words accurately and identify four alphabet letters.',
       'criteria': 'four accurately spelled words and four correctly named letters.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 105: {'pin': 'aef27271440299ae27b8d1cf88c52046ba2b7d4e50086f067fe4126f547a372b',
       'steps': [['1. Teacher models a short chant and changes one action while keeping the beat and repeated '
                  'opening line.',
                  '2. Pupils try one different line and check it still fits the beat.'],
                 ['1. Teacher gives pairs four action slots and checks their new combination makes sense.',
                  '2. Pupils compose four lines, perform them, and swap two ability questions about their '
                  'robots.'],
                 ['1. Teacher checks the four-line chant for original choices and hears two actual individual '
                  'ability exchanges.',
                  "2. Pupils present their chant and ask/answer about actions in their or a partner's "
                  'version.']],
       'prior': 'Chant starter: Robot, robot, bend and stretch. / Robot, robot, catch and fetch. / Robot, '
                'robot, touch the ground. / Robot, robot, turn around.',
       'diff': 'Support: give only a repeated opening. Extend: compose an original closing line.',
       'materials': 'Original robot chant starter, action cards, four-line strip and a steady beat.',
       'opening': 'Clap a beat and have pupils add one robot action to it.',
       'closure': 'Repeat a line a pupil invented.',
       'titles': ['Activity 1 — Change the actions in a chant', 'Activity 2 — Perform and interview the robot'],
       'objectives': 'Pupils create a four-line robot chant and ask and answer two questions about robot '
                     'abilities.',
       'criteria': 'one original four-line chant and two ability question-and-answer exchanges.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 106: {'pin': '9b6c4961b1b7541927c2a0fc3b39825aa5e71af8f58d41ac7ce12bfa994132ea',
       'steps': [['1. Teacher points to the phonics illustration; models /g/ at the start of a new rehearsal '
                  'word and at the end of another.',
                  '2. Pupils hear the sound, repeat it and signal the position in the rehearsal words.'],
                 ['1. Teacher says four target words aloud before revealing their print, then puts out the '
                  'first/last mats.',
                  '2. Pupils repeat go, game, bag and leg and sort each printed item to the correct mat.'],
                 ['1. Teacher checks /g/ in all four spoken answers and four positions, one at a time.',
                  '2. Pupils reproduce each sound within the word, then indicate the printed first/last '
                  'position independently.']],
       'prior': 'The SB p.99 phonics picture includes /g/ words; practise first and final positions '
                'separately.',
       'diff': 'Support: repeat the practice model and use position icons. Extend: classify a new familiar /g/ '
               'word.',
       'materials': 'SB p.99 phonics picture; original practice cards go, game, bag, leg and initial/final '
                    'mats.',
       'opening': 'Show the go-kart illustration and invite pupils to listen for one sound.',
       'closure': 'Contrast one word beginning with /g/ and one ending with it.',
       'titles': ['Activity 1 — Hear and reproduce the /g/ sound', 'Activity 2 — Locate /g/ in printed words'],
       'objectives': 'Pupils recognise and reproduce /g/ in four familiar words and identify initial or final '
                     '/g/ in printed words.',
       'criteria': 'four correct /g/ responses and four initial/final sound identifications.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 107: {'pin': 'a40855d216d7c5c0c801b29ce5c2a59af44ceaa2f9d5d1f22850a3cf3dca196e',
       'steps': [['1. Teacher uses the p.100 activity pictures to model a basic personal ability question and '
                  "record the partner's real reply.",
                  '2. Pupils compare how yes and no answers look on the practice slip.'],
                 ['1. Teacher asks each pupil to interview a partner using three different action cues and to '
                  'retain the actual answers.',
                  '2. Pupils ask three questions, then write two complete question-and-answer pairs from the '
                  'interview.'],
                 ['1. Teacher hears three spoken questions and compares two written pairs with the response '
                  'notes.',
                  '2. Pupils hand in individual writing and show the interview notes if the teacher checks an '
                  'answer.']],
       'prior': 'The p.100 survey asks classmates about personal abilities.',
       'diff': 'Support: offer icons and one question stem. Extend: substitute a new ability and add a '
               'question.',
       'materials': 'SB p.100 survey pictures; three question cards and a two-row writing slip.',
       'opening': 'Point to p.100 survey pictures and elicit familiar actions.',
       'closure': 'Report one true classmate answer without guessing.',
       'titles': ['Activity 1 — Model a real ability survey',
                  'Activity 2 — Ask, listen and write what was said'],
       'objectives': "Pupils ask three basic questions about a partner's abilities and write two survey "
                     'questions with their answers.',
       'criteria': 'three appropriate spoken questions and two written question-and-answer pairs.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 108: {'pin': 'bfb28e6db338430a34a8958ddbce12ac1e86eeca74b0651053176b30358024de',
       'steps': [['1. Teacher uses p.101 creature pictures to elicit two relevant features, then uses an '
                  'original creature to model joining features with and.',
                  '2. Pupils move two feature cards into a sentence frame, then point to the conjunction.'],
                 ['1. Teacher gives original robot-creature prompts or allows a quick sketch; pupils plan '
                  'three robot descriptions with and.',
                  '2. Pupils write their own three sentences, then use two marks to check initial capitals and '
                  'full stops.'],
                 ['1. Teacher checks three meaningful uses of and and counts the capitals and full stops '
                  'separately; notes any prompts.',
                  '2. Pupils hand in individual sentences and underline one pair they have joined.']],
       'prior': 'Practise joining two words or phrases that tell us about one creature. Example: It has three '
                'ears and a short tail.',
       'diff': 'Support: use paired feature icons without a complete sentence. Extend: change two features and '
               'rewrite the description.',
       'materials': 'SB p.101 creature pictures; original picture cards with paired features; writing slips.',
       'opening': 'Choose two features from one creature picture on p.101.',
       'closure': 'Read one pupil sentence and name the two features it joins.',
       'titles': ['Activity 1 — Join two features', 'Activity 2 — Describe your creature'],
       'objectives': "Pupils write three robot sentences using 'and' to connect words or phrases and apply "
                     'capitals and full stops.',
       'criteria': 'three appropriate conjunction uses and accurate capitals and full stops.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'}})

_Y2_EDITORIAL.update({109: {'pin': '2b5c6285e5e9ac7014c4f27d5be1bffc0c7e6c73ff507b7372b6f4ae13742070',
       'steps': [['1. Teacher compares two similar action pictures and models finding the movement word on a '
                  'second reading.',
                  '2. Pupils reread a practice clue, point to its key word and confirm or change their picture '
                  'choice.'],
                 ['1. Teacher gives three new printed clues and covers the printed labels before four guided '
                  'spellings.',
                  '2. Pupils reread and choose the movements, then label swim, walk, run and stand from '
                  'picture cues.'],
                 ['1. Teacher asks pupils to explain three meanings after rereading using a picture or key '
                  'word, and checks four guided spellings separately.',
                  '2. Pupils show which printed word changed or confirmed their choice and hand in four '
                  'labels.']],
       'prior': 'The skeleton picture page shows movements including swimming, walking, running, sitting and '
                'standing.',
       'diff': 'Support: offer two pictures at a time. Extend: distinguish a new printed clue without prompts.',
       'materials': 'SB p.102, three original written clue cards and four simple action visuals.',
       'opening': 'Copy a seated or standing pose shown on p.102.',
       'closure': 'Share a clue that helped someone change their answer.',
       'titles': ['Activity 1 — Reread and change the first choice', 'Activity 2 — Label skeleton actions'],
       'objectives': 'Pupils reread three short sentences to clarify meaning and spell four familiar words in '
                     'guided writing.',
       'criteria': 'three meaning explanations after rereading and four accurately spelled familiar words.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 110: {'pin': '64774e08c7458ddad0a75a5458cbc6b315e8388746cbcf9c86d733a9418a6707',
       'steps': [['1. Teacher reads the rhyme to a steady beat without giving spoken commands.',
                  '2. Pupils choose gestures for tap, wave and turn when they hear them in the rhyme.'],
                 ['1. Teacher rereads it, then puts it away and models a true personal ability statement.',
                  '2. Each pupil says two true statements about their own abilities using different cards.'],
                 ['1. Teacher scores the three non-verbal rhyme responses separately from two personal '
                  'statements.',
                  '2. Pupils perform the three gestures and make two independent personal statements.']],
       'prior': 'Original rhyme: My robot taps its feet. / My robot waves to greet. / My robot turns around. / '
                'Then rests without a sound.',
       'diff': 'Support: preview movement icons. Extend: make a third statement without choosing a card.',
       'materials': 'Teacher-created action rhyme, gesture icons and two personal action cards.',
       'opening': 'Ask pupils to show a quiet robot tap.',
       'closure': 'Share one ability a classmate did not expect.',
       'titles': ['Activity 1 — Move with the rhyme', 'Activity 2 — Say what you can do'],
       'objectives': 'Pupils respond to a short rhyme using three actions and give two simple personal '
                     'statements.',
       'criteria': 'three appropriate non-verbal responses and two clear personal statements.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 111: {'pin': 'ac68df577db6756fe7feeb8b059d7df8e6325785a71f50e199cc39cd1bc70239',
       'steps': [['1. Teacher models listening to a short supported question about a different robot and '
                  'picking the key visual detail.',
                  '2. Pupils test a practice question by showing a picture answer and indicating the visual '
                  'clue.'],
                 ['1. Teacher asks, “Which has a square head? Which has one green eye? Which has short arms?” '
                  'Then use wave and turn picture cues for two new messages.',
                  '2. Pupils point or mark three answers, then use motion icons to identify two different '
                  'messages.'],
                 ['1. Teacher checks three supported question answers and two message choices, asking pupils '
                  'to show the relevant clue.',
                  '2. Pupils give their own answers before comparing with a partner.']],
       'prior': 'Use robot shape and colour to work out what a short supported question or message means.',
       'diff': 'Support: use one cue in rehearsal; extend with a new message and no teacher gesture.',
       'materials': 'Robot A: square head, two blue eyes, short arms. Robot B: round head, one green eye, long '
                    'arms. Two original action message icons.',
       'opening': 'Show two different robot heads and elicit one difference.',
       'closure': 'Ask pupils which picture clue helped them most.',
       'titles': ['Activity 1 — Answer supported questions',
                  'Activity 2 — Identify a message from its picture clue'],
       'objectives': 'Pupils understand three supported short questions and use visual clues to identify two '
                     'spoken messages.',
       'criteria': 'three accurate question responses and two correctly interpreted visual-clue messages.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 112: {'pin': 'cdb3551ca1222f3c004b7cd1e96a2a656991c029b38f8c1a3a0069d3087cf0db',
       'steps': [['1. Teacher models a short exchange with a hidden action icon and an actual answer.',
                  '2. Pupils practise both turns once; then sort three different question icons.'],
                 ['1. Teacher sets up paired interviews with rotating question and answer roles.',
                  '2. Each pupil asks and answers three questions, then responds to two new short questions '
                  'from the teacher using the remaining pictures.'],
                 ['1. Teacher observes three pupil-led exchanges and checks two supported listening answers '
                  'separately.',
                  '2. Pupils record what the partner said and submit their own two listening choices.']],
       'prior': 'Short ability questions and true answers using action pictures.',
       'diff': 'Support: offer one question stem and icons. Extend: introduce a different ability.',
       'materials': 'Action icon sets, three-row interview slip and two separate teacher question cards.',
       'opening': 'Mime an action classmates can guess.',
       'closure': 'Share one ability found in the interview.',
       'titles': ['Activity 1 — Interview by asking and answering', 'Activity 2 — Listen to two new questions'],
       'objectives': 'Pupils ask and answer three questions about ability and understand two short supported '
                     'questions.',
       'criteria': 'three ability exchanges and two accurate responses to supported questions.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 113: {'pin': 'b86288fd8985a9739451571b941b2b4ea74f8d936b8b2c43fdddb97ae852e0d2',
       'steps': [['1. Teacher uses an unscored written clue and models finding the detail that distinguishes '
                  'two pictures.',
                  '2. Pupils match the practice clue and point to the word used as evidence.'],
                 ['1. Teacher gives five printed clues, including two for which both robots share a feature '
                  'but differ in another.',
                  '2. Pupils select each detail; reread the two close clues and underline the word that '
                  'resolves the choice.'],
                 ['1. Teacher checks at least four of five details and two independent rereading corrections '
                  'or explanations.',
                  '2. Pupils submit their five choices and show two underlined clues.']],
       'prior': 'Printed clues: Both robots have red arms, but A has one eye and B has two. A can wave; B can '
                'turn. Build five detail questions (A/B) from these sentences.',
       'diff': 'Support: remove one distractor picture. Extend: write a new short clue for a peer.',
       'materials': 'Two robot visuals and five original written clue strips; two close-choice strips.',
       'opening': 'Compare two similar robot pictures before revealing words.',
       'closure': 'Explain why one picture was not the correct choice.',
       'titles': ['Activity 1 — Read for key details', 'Activity 2 — Reread close choices'],
       'objectives': 'Pupils identify four of five details in simple printed sentences and reread two '
                     'sentences to clarify meaning.',
       'criteria': 'four accurate detail choices and two demonstrated rereading strategies.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 114: {'pin': '2b93dee9c1a910f1679234af3149077ec780dbfec0ef7c7d3a5318d52054aa24',
       'steps': [['1. Teacher models recording one real yes/no result and turning it into a simple report '
                  'sentence.',
                  '2. Pupils practise adding a capital and full stop to a separate example.'],
                 ['1. Teacher guides pupils to collect three short survey results, then gives time to plan and '
                  'draft three sentences.',
                  '2. Pupils draft from their own chart, mark the capitals and stops, and prepare a clean '
                  'final version.'],
                 ['1. Teacher checks plan, draft and final sentences for accurate transfer and punctuation.',
                  '2. Pupils hand in their planning chart and three corrected sentences.']],
       'prior': 'Use a three-row plan of actual responses from a short ability survey.',
       'diff': 'Support: begin with a three-box organiser. Extend: combine two results in a fourth statement.',
       'materials': 'Survey chart, drafting slip, coloured punctuation pencils.',
       'opening': 'Ask an ability question and show how to record one real response.',
       'closure': 'Share a before-and-after correction.',
       'titles': ['Activity 1 — Plan a mini survey report', 'Activity 2 — Draft, check and rewrite'],
       'objectives': 'Pupils plan, draft and write three simple survey-report sentences using capitals and '
                     'full stops correctly.',
       'criteria': 'three planned and drafted sentences with correct sentence capitals and full stops.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 115: {'pin': '4ffc3a468fdfa0b1a8678778ada8bc04f76d6fea42439c124f47137e978ccbe5',
       'steps': [['1. Teacher models two new short lines and asks how a robot can offer or give help.',
                  '2. Pupils choose actions and try practising the beat without copying a full chant.'],
                 ['1. Teacher hands out separate props so groups must ask for help or attention to complete a '
                  'four-line chant.',
                  '2. Each pupil contributes a line or variation and makes two genuine requests while '
                  'preparing.'],
                 ['1. Teacher checks creative contributions and two suitable requests per pupil as separate '
                  'evidence.',
                  '2. Pupils perform the original four lines and respond naturally to the requests they '
                  'receive.']],
       'prior': 'An original service-robot chant can have a start cue, a request, a helpful action and a '
                'closing line.',
       'diff': 'Support: show a starter and one polite request frame. Extend: add an original closing rhyme.',
       'materials': 'Teacher-created rhythm cue, task picture cards and small props for the requests.',
       'opening': 'Clap a short beat and name a classroom job a robot could do.',
       'closure': 'Repeat one new line chosen by pupils.',
       'titles': ['Activity 1 — Invent a service-robot chant', 'Activity 2 — Ask for help or attention'],
       'objectives': 'Each pupil helps create a four-line robot chant and uses two suitable questions or '
                     'statements to request attention or help.',
       'criteria': 'one four-line imaginative chant and two appropriate requests for attention or help.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 116: {'pin': 'cb4d85323182db66626e8900bbb8dbd3f440a8f6e936e7b9adf741bbbcefc8fe',
       'steps': [['1. Teacher models reading a simple body-part clue and finding the named part in the '
                  'diagram.',
                  '2. Pupils use one practice clue and point to the word that helps them decide.'],
                 ['1. Teacher provides five new printed clues and shows how to nod or point to acknowledge a '
                  "partner's check.",
                  '2. Pupils find each detail and practise two appropriate gestures while checking one clue '
                  'together.'],
                 ['1. Teacher collects five individual reading choices and observes two non-verbal responses.',
                  '2. Pupils submit their reading choices and demonstrate both gestures in a short exchange.']],
       'prior': 'Use printed clues for head, knee, foot and arm. Example: My foot is in my shoe. Finish with a '
                'different clue for an arm, not a repeat of the model.',
       'diff': 'Support: use bigger labels and one choice at a time. Extend: write one short clue for another '
               'body part.',
       'materials': 'SB p.103 body diagrams and five new simple written clue strips.',
       'opening': 'Find the head and knee in the book illustration.',
       'closure': 'Share a gesture that showed someone understood.',
       'titles': ['Activity 1 — Find the written body clue',
                  'Activity 2 — Show understanding without interrupting'],
       'objectives': 'Pupils identify four of five details in simple printed sentences and use two appropriate '
                     'non-verbal responses during exchanges.',
       'criteria': 'four correct reading details and two appropriate non-verbal interaction cues.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 117: {'pin': 'c84787dfd1f8cf711de50ddf8d522397957e80f3fe7e32bff98a6cafc020bab0',
       'steps': [['1. Teacher models planning three visible details from a new robot pet rather than copying '
                  'the book model.',
                  '2. Pupils pick a card or sketch briefly and organise three details before writing.'],
                 ['1. Teacher guides independent descriptions and keeps two listening descriptions separate '
                  'from the writing task.',
                  '2. Pupils write three short sentences and listen to the two teacher descriptions without '
                  'viewing their texts.'],
                 ['1. Teacher checks three written descriptions and asks pupils to choose each spoken '
                  "description's main subject.",
                  '2. Pupils hand in their descriptions and choose two whole-picture answers, not isolated '
                  'features.']],
       'prior': 'Teacher-only listening models: One pet has fins, a tail and swims in a tank; the other has '
                'eight legs and makes a web. Choose a whole pet: fish or spider.',
       'diff': 'Support: offer three feature icons. Extend: read a description for partners to guess.',
       'materials': 'SB p.104, original robot-pet cards and two teacher-written spoken descriptions.',
       'opening': 'Look at p.104 and predict what a robot pet could look like.',
       'closure': 'Give a clue so classmates can guess a robot pet.',
       'titles': ['Activity 1 — Plan and write a robot-pet description',
                  'Activity 2 — Identify what a spoken text is about'],
       'objectives': 'Pupils describe a robot in three short written sentences and identify the main idea of '
                     'two spoken descriptions.',
       'criteria': 'three clear written descriptions and two accurate spoken main-idea choices.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 118: {'pin': '11eaad78c0934ba7c5d2ef61552ea5cd88f64cc983e5be3fc193ac8c00dbd32f',
       'steps': [['1. Teacher models three useful non-verbal responses during a shared task: nod, point and '
                  'raise a hand for attention.',
                  '2. Pupils practise choosing a gesture that fits each simple poster scenario.'],
                 ["1. Teacher gives partners different pictures and labels so they need each other's help to "
                  'finish the poster.',
                  '2. Each pupil uses three appropriate gestures and asks two real polite questions to obtain '
                  'a picture or find a label.'],
                 ['1. Teacher observes and records three gestures and two requests per pupil, noting any '
                  'modelled prompt.',
                  '2. Pupils use their own turns and present the finished poster briefly.']],
       'prior': 'SB p.105 poster shows pupils finding body pictures and putting them on a shared poster.',
       'diff': 'Support: provide gesture icons and one request stem. Extend: offer help without a prompt.',
       'materials': 'SB p.105, small poster card, teacher-made body icons and labels.',
       'opening': 'Notice what each partner does in the p.105 poster pictures.',
       'closure': 'Ask pupils which gesture or request helped the pair.',
       'titles': ['Activity 1 — Use gestures in real poster teamwork',
                  'Activity 2 — Request help with the poster'],
       'objectives': 'Pupils use three suitable non-verbal responses during poster teamwork and make two '
                     'polite requests for help.',
       'criteria': 'three appropriate nods, gestures or eye-contact responses and two suitable help requests.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 119: {'pin': 'ef746000b77b3a9759700e2180cb0263903b9f2a15c6639acf2515a16d25c669',
       'steps': [['1. Teacher models listening to a detail about one practice poster, then points to the '
                  'evidence without displaying text.',
                  '2. Pupils show a true/false card and check the exact detail in the picture.'],
                 ['1. Teacher reads five original supported statements about the two new posters, then gives '
                  'four body words to find.',
                  '2. Pupils judge each claim, then find four words in a picture dictionary: eyes and ears '
                  '(head); hands and feet (not on the head).'],
                 ['1. Teacher records at least four of five listening details and checks four dictionary '
                  'categories.',
                  '2. Pupils submit separate listening and dictionary answers and show one entry they found.']],
       'prior': 'Original poster A: girl, two hands, closed eyes; B: boy, open eyes, one raised hand. Five '
                'claims: A has two hands; B has closed eyes; A has open eyes; B raises one hand; A raises both '
                'hands. Key: T,F,F,T,F.',
       'diff': 'Support: rehearse with large icons. Extend: find and sort two more body words.',
       'materials': 'SB p.105, two original posters, listening response strip and picture dictionary.',
       'opening': 'Look at the p.105 poster and recall two body words.',
       'closure': 'Explain which visual detail made one statement false.',
       'titles': ['Activity 1 — Listen for exact poster details', 'Activity 2 — Use a picture dictionary'],
       'objectives': 'Pupils identify four of five details from spoken true/false statements and categorise '
                     'four body-part words using a picture dictionary.',
       'criteria': 'four correct listening judgements and four correctly categorised picture-dictionary words.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 120: {'pin': '9f52759208203556859803f4ce1cdcd9747b4a4ec87fd9fd60acf3e971e133fc',
       'steps': [['1. Teacher reads the rhyme with expressive rhythm and pauses without giving direct '
                  'commands.',
                  '2. Pupils choose suitable movements for tap, clap and wave.'],
                 ['1. Teacher models pacing and clear final words on one separate practice line.',
                  '2. Pupils rehearse in pairs, then recite three lines with a steady rhythm and intelligible '
                  'words.'],
                 ['1. Teacher records three non-verbal responses and three intelligible lines separately.',
                  '2. Pupils demonstrate each form of appreciation without being led through every action.']],
       'prior': 'Original rhyme: Robot feet tap, tap, tap. / Robot hands clap, clap, clap. / Robot turns and '
                "waves goodbye. / Robot's sleepy, so am I.",
       'diff': 'Support: use icons and a steady clap cue. Extend: change one line and retain the beat.',
       'materials': 'Teacher-created rhyme, three movement icons and teacher observation record.',
       'opening': 'Tap a quiet beat and have pupils copy it at their seats.',
       'closure': 'Repeat the favourite line with the chosen movement.',
       'titles': ['Activity 1 — Respond to an action rhyme', 'Activity 2 — Recite with a steady beat'],
       'objectives': 'Pupils demonstrate appreciation with three actions and recite three lines using rhythm '
                     'and intonation.',
       'criteria': 'three appropriate actions and three intelligibly recited lines.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'}})

_Y2_EDITORIAL.update({121: {'pin': 'b858731a6aab125802458a66e2aa06bd42584ce377d4ec64fb45a9d7c5fd88ac',
       'steps': [['1. Teacher models hearing a whole sentence and identifying a detail using an unscored robot '
                  'picture.',
                  '2. Pupils select the picture supported by the detail and point to the part they heard.'],
                 ['1. Teacher describes A round, B short, A three lights, B square and B two lights in five '
                  'full sentences.',
                  '2. Pupils mark A/B independently, then spell head, arm, leg and hand with visual support '
                  'and examples covered.'],
                 ['1. Teacher checks the listening key A,B,A,B,B and four whole-word spellings separately.',
                  '2. Pupils hand in the five choices and four written words, identifying one clue they '
                  'used.']],
       'prior': 'Robot A: tall, round head, three lights. Robot B: short, square head, two lights. Both have '
                'arms.',
       'diff': 'Support: allow one replay and large pictures. Extend: distinguish a new clue containing two '
               'features.',
       'materials': 'Two original contrasting robot cards; shuffled answer slips; head, arm, leg and hand '
                    'picture cues.',
       'opening': 'Reveal two silhouettes and ask which is taller.',
       'closure': 'Share one listening clue without naming the robot.',
       'titles': ['Activity 1 — Compare robots by listening', 'Activity 2 — Spell the familiar parts'],
       'objectives': 'Pupils identify four of five spoken robot details and spell four familiar words '
                     'accurately in guided writing.',
       'criteria': 'four accurate listening choices and four correctly spelled familiar words.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 122: {'pin': '442c0ab5060b265fd67b2b3b02cf53ee7481c98271a2029f0e22684d2657ec13',
       'steps': [['1. Teacher models describing a different robot without showing its picture or naming its '
                  'card.',
                  '2. Pupils practise giving one detail about shape or colour and asking a partner to point to '
                  'the object.'],
                 ['1. Teacher assigns each pupil an unseen card and asks them to describe three distinct '
                  'features aloud.',
                  '2. Partners identify the robot and swap turns; each pupil then writes two descriptions of a '
                  'different object card.'],
                 ['1. Teacher listens for three clear oral features and checks the two independent written '
                  'descriptions against the cards.',
                  '2. Pupils show their card only after the oral turn and hand in their two statements.']],
       'prior': 'Create three unusual robot cards with distinct shape, colour and arm length.',
       'diff': 'Support: use a shape and colour icon bank. Extend: contrast two similar objects.',
       'materials': 'Original robot cards A blue/oval/long arms, B red/square/short arms, C yellow/round/long '
                    'arms; slips.',
       'opening': 'Show three heads of different shapes and identify what differs.',
       'closure': 'Read one anonymous clue and let the class point to the robot.',
       'titles': ['Activity 1 — Describe objects so others can find them',
                  'Activity 2 — Transfer two descriptions to writing'],
       'objectives': 'Pupils describe three robot features orally and write two short object descriptions.',
       'criteria': 'three clear oral object descriptions and two accurate written descriptions.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 123: {'pin': '4966839cd772fce3ebcc1b36b2251cd4600e8305f259a6252fb7b85a881f0be6',
       'steps': [['1. Teacher models locating one explicit detail in a practice card and covering the '
                  'illustration until it is found.',
                  '2. Pupils practise underlining the exact word that supports their answer.'],
                 ['1. Teacher gives five questions on wheels, bag, red button, box and green light; asks '
                  'pupils to check the printed text.',
                  '2. Pupils record A/B, then close the cards and spell bag, box, red and leg using pictures.'],
                 ['1. Teacher marks five fact prompts with key A,A,A,B,B and checks four separate familiar '
                  'spellings.',
                  '2. Pupils hand in reading choices, show one evidence word and submit the four spellings.']],
       'prior': 'Printed card A: the robot rolls on wheels, carries a bag and has a red button. Card B: it '
                'grips a box and has a green light.',
       'diff': 'Support: use larger print and one question at a time. Extend: write one new printed fact for a '
               'group.',
       'materials': 'Two printed robot cards; five fact prompts; picture cards for bag, box, red, and leg.',
       'opening': 'Reveal a robot carrying a box and elicit a short description.',
       'closure': 'Show which printed word helped pupils find a fact.',
       'titles': ['Activity 1 — Find specific facts in print', 'Activity 2 — Spell four words from pictures'],
       'objectives': 'Pupils identify four of five details in simple printed sentences and spell four familiar '
                     'words accurately.',
       'criteria': 'four correct reading details and four accurately spelled familiar words.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 124: {'pin': '659db66654d34b5ff512a6f23f17984ad1fd9130b73971c511861a64bcea1222',
       'steps': [['1. Teacher uses an unscored robot to model recording three useful picture notes before '
                  'writing.',
                  '2. Pupils select their own robot and draw or label one feature in each column.'],
                 ['1. Teacher demonstrates changing a missing capital and full stop without rewriting the rest '
                  'of a practice sentence.',
                  '2. Pupils draft three sentences from their planner and mark the capital and full stop in '
                  'each before making a final copy.'],
                 ['1. Teacher checks three distinct planned, drafted and revised sentences, then checks '
                  'punctuation separately.',
                  '2. Pupils hand in the planner and draft with visible edits, alongside the final copy.']],
       'prior': 'Robot planning icons show shape, movement and a useful job, for three distinct sentences.',
       'diff': 'Support: use icon prompts and one starter. Extend: revise one sentence to add a clearer '
               'detail.',
       'materials': 'Three-column planning slip, original robot visuals, draft paper and a coloured pencil.',
       'opening': 'Imagine a robot that does one useful job in class.',
       'closure': 'Show a correction that made one sentence easier to read.',
       'titles': ['Activity 1 — Plan three features', 'Activity 2 — Draft and revise robot sentences'],
       'objectives': 'Pupils plan, draft and write three simple robot sentences with correct capitals and full '
                     'stops.',
       'criteria': 'three planned and revised sentences with accurate sentence capitals and full stops.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 125: {'pin': '77b6b2178c95dabd628649a8b901ac44eaf29633c26a7497f6d325518a649fb9',
       'steps': [['1. Teacher reads the short story once, pointing to a simple scene at the beginning, middle '
                  'and end.',
                  '2. Pupils quietly select three details they found interesting, rather than repeating a '
                  'supplied answer.'],
                 ['1. Teacher rereads the story and asks about the umbrella colour, where it landed and who '
                  'fetched it.',
                  '2. Pupils name three relevant details, then answer the three supported questions without '
                  'seeing a printed script.'],
                 ['1. Teacher records the three story details separately from answers green, bench and a girl.',
                  '2. Pupils give a personal detail choice and their individual narrative answers.']],
       'prior': 'Original story: Zia the robot carried a green umbrella. Wind blew it onto a bench. A girl '
                'fetched it; they sheltered under it.',
       'diff': 'Support: make two-picture choices available. Extend: retell the ending and say why it was '
               'memorable.',
       'materials': 'Three original scene pictures and three detail prompts; listening tally.',
       'opening': 'Show a robot with a closed umbrella and ask what could happen.',
       'closure': 'Invite one different favourite detail from two pupils.',
       'titles': ['Activity 1 — Notice what makes a story interesting',
                  'Activity 2 — Listen again for narrative details'],
       'objectives': 'Pupils name three interesting story details and answer three supported questions about a '
                     'short narrative.',
       'criteria': 'three relevant story details and three accurate narrative responses.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 126: {'pin': '8ac45b2aa8e46ee86982d9757610fae5dd2dbbabb04ac52134f6b50bd9983c18',
       'steps': [['1. Teacher models listening for the whole action in a different practice sentence rather '
                  'than waiting for one noun.',
                  '2. Pupils identify the activity and show one picture clue that supports the choice.'],
                 ['1. Teacher reads three original single-sentence messages: building a sandcastle, looking '
                  'for shells and taking a photo.',
                  '2. Pupils select three whole-activity pictures, then interpret two new short messages '
                  'supported by a raised camera and a bucket placed in sand.'],
                 ['1. Teacher checks three main-idea choices and two separate interpretations with one '
                  'supported reading of each message.',
                  '2. Pupils hand in five decisions and point out what they used for one visual clue.']],
       'prior': 'SB p.106 shows beach activities such as making sandcastles, looking for shells and taking '
                'photos.',
       'diff': 'Support: use two strongly distinct actions in practice. Extend: pick the incorrect scene and '
               'explain why.',
       'materials': 'SB p.106 scene, three whole-scene picture cards, two separate visual clues.',
       'opening': 'Ask pupils to show an action they notice in the beach scene.',
       'closure': 'Say which visual clue helped pupils work out the action.',
       'titles': ['Activity 1 — Identify the message about an activity',
                  'Activity 2 — Use two visual clues to infer meaning'],
       'objectives': 'Pupils identify the main idea of three simple spoken beach sentences and interpret two '
                     'messages using visual clues.',
       'criteria': 'three correct main-idea choices and two correct visual-clue interpretations.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 127: {'pin': '1df97dab409d71240db913b99a9f664c801072623a7bd684ccc8de0f2fb11eea',
       'steps': [['1. Teacher shows a p.107 suggestion, then contrasts it with a personal-information question '
                  'about a classmate.',
                  '2. Pupils practise asking for a name, an age, and a favourite beach activity as three '
                  'distinct questions.'],
                 ['1. Teacher pairs pupils for a quick interview, then shows two new pictures while reading '
                  'short messages about the actions.',
                  '2. Pupils ask three authentic partner questions; afterwards they interpret two visually '
                  'supported messages independently.'],
                 ['1. Teacher records three personal-information questions and checks two illustrated message '
                  'choices separately.',
                  '2. Pupils submit the interview notes and indicate the visual detail used in one message.']],
       'prior': 'SB p.107 models beach suggestions and replies; personal information questions are an original '
                'follow-up.',
       'diff': 'Support: provide icons and one question frame. Extend: ask a new personal-information '
               'question.',
       'materials': 'SB p.107 illustrated suggestions, partner prompt slips, two new action pictures.',
       'opening': 'Point out a p.107 scene and ask what the children might want to do.',
       'closure': 'Invite one pupil to share something they learned about a partner.',
       'titles': ['Activity 1 — Ask about a real partner', 'Activity 2 — Interpret a new illustrated message'],
       'objectives': 'Pupils ask three basic questions to find out personal information and interpret two '
                     'messages using visual clues.',
       'criteria': 'three appropriate personal-information questions and two understood visual-clue messages.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 128: {'pin': 'e74a4b9f9cfd190bec185a3d7cd9c40dc579e4a812d4ae1943c981a9dd623803',
       'steps': [['1. Teacher recalls four picture words, models a different short spelling, then hides the '
                  'printed labels.',
                  '2. Pupils write sand, fish, sea and shell with picture guides only.'],
                 ['1. Teacher reads five new details: a red bucket, two shells, a blue towel, three fish and a '
                  'green hat.',
                  '2. Pupils mark the correct colour or number in each row without reading the script.'],
                 ['1. Teacher checks four spellings independently and records at least four correct listening '
                  'details.',
                  '2. Pupils submit their spelling slip and listening choices as two separate pieces of '
                  'evidence.']],
       'prior': 'SB p.108 holiday song shows beach actions; spelling and detail sentences below are '
                'teacher-created.',
       'diff': 'Support: rehearse one practice word slowly. Extend: add a new detail before another pupil '
               'listens.',
       'materials': 'SB p.108 action pictures; sand, fish, sea and shell picture labels; five-choice response '
                    'strip.',
       'opening': 'Name one action from the holiday picture.',
       'closure': 'Share a spelling clue for one challenging word.',
       'titles': ['Activity 1 — Spell four beach words', 'Activity 2 — Listen for five specific details'],
       'objectives': 'Pupils spell four familiar beach words accurately and identify four of five details in '
                     'spoken sentences.',
       'criteria': 'four accurate guided spellings and four correct listening details.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 129: {'pin': '4a69894955911a59258c9f7c0e04fd770071eff5c81781f490d3358c934b63f2',
       'steps': [['1. Teacher compares two p.109 choices and models looking back for one printed location '
                  'word.',
                  '2. Pupils read a different sample and point to the word that makes one picture correct.'],
                 ['1. Teacher gives the short original text, then asks about the shell location, kite count, '
                  'box colour, book colour and bag colour.',
                  '2. Pupils answer five details, then tell a partner two true facts about what they carry or '
                  'where it is.'],
                 ['1. Teacher checks four of five printed details and two intelligible personal statements.',
                  '2. Pupils show their own answer strip and say both personal statements without copying the '
                  'text.']],
       'prior': 'New text linked to p.109: A shell is on the sandcastle. Two kites are in a blue box. A red '
                'book is in a green bag.',
       'diff': 'Support: offer two pictures per clue. Extend: write one fresh location question for a partner.',
       'materials': 'SB p.109 location pictures, original print strip and five small location/colour cards.',
       'opening': 'Look at the toy pictures and name an object, not its location yet.',
       'closure': 'Have pupils point to a word that helped solve a detail.',
       'titles': ['Activity 1 — Read for locations and colours', 'Activity 2 — Say two personal statements'],
       'objectives': 'Pupils locate four of five details in a beach passage and give two simple statements '
                     'about themselves.',
       'criteria': 'four correct reading details and two intelligible personal statements.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 130: {'pin': 'b8d95f534b54c5015c987d406d281c71d360a5f000d49dfbf1671c2a54faaf78',
       'steps': [['1. Teacher models three lines with rhythm and stresses the key words rather than reading at '
                  'high speed.',
                  '2. Pupils echo, rehearse in pairs and say three lines to a steady count.'],
                 ['1. Teacher models initial, middle and final sounds in an unscored short word, then says '
                  'sun, cap and dip.',
                  '2. Pupils tap three sound boxes for each word and indicate the beginning, middle and end '
                  'sounds.'],
                 ['1. Teacher checks three intelligible rhythmic lines and the three separate sound sequences.',
                  '2. Pupils recite independently and demonstrate sounds with counters rather than letter '
                  'names.']],
       'prior': 'Original rhyme: I wear my cap beside the sea. / The warm sun shines on you and me. / We dip '
                'our toes, then clap with glee.',
       'diff': 'Support: slow the beat and use counters. Extend: replace one initial sound to make a new word.',
       'materials': 'Teacher-created rhyme, simple sound boxes and picture cards sun, cap and dip.',
       'opening': 'Clap a steady beat, then add one spoken beach word.',
       'closure': 'Repeat the most clearly spoken line together.',
       'titles': ['Activity 1 — Recite an action rhyme', 'Activity 2 — Hear sounds in three words'],
       'objectives': 'Pupils recite three lines with rhythm and identify beginning, middle and ending sounds '
                     'in three familiar words.',
       'criteria': 'three intelligible rhythmic lines and three accurate sound sequences.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 131: {'pin': '681320971b5c257e3c67777d4dec70dfdd0d2ed982edaa322a9ec670989bb4f1',
       'steps': [['1. Teacher models listening to a different picture detail and shows how to check it against '
                  'an illustration.',
                  '2. Pupils practise identifying which picture item matches a full sentence.'],
                 ['1. Teacher reads five supported sentences about the hat, shells, kite, fish and bag, '
                  'emphasising no answer beforehand.',
                  '2. Pupils mark their choices, then write two short captions using and to join two words or '
                  'phrases in each.'],
                 ['1. Teacher scores at least four listening responses and checks two meaningful captions with '
                  'and separately.',
                  '2. Pupils hand in their choices and show the two elements joined in each caption.']],
       'prior': 'Original scene: a red hat on a towel; two shells by the bucket; a blue kite; three fish near '
                'rocks; a green bag by a chair.',
       'diff': 'Support: show a pair of picture cues instead of a complete caption. Extend: change one feature '
               'in a caption.',
       'materials': 'Teacher-created beach scene and separate response slips; two small caption picture '
                    'prompts.',
       'opening': 'Ask pupils to find a beach object from an oral clue.',
       'closure': 'Share one caption and identify the two joined ideas.',
       'titles': ['Activity 1 — Locate details in a beach picture',
                  'Activity 2 — Write captions joining two ideas'],
       'objectives': 'Pupils identify four of five spoken beach details and write two short captions.',
       'criteria': 'Four correct listening responses and two meaningful captions.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 132: {'pin': '2036fca683825c4801e01fa310d6fe996fde1a7eba2ea74e7b73ceff44174baf',
       'steps': [['1. Teacher models one true personal preference and how a nod or pointing invites the '
                  "partner's turn.",
                  '2. Pupils choose three action cards and practise one preference without reading a whole '
                  'sentence.'],
                 ['1. Teacher pairs pupils and sets a short challenge to agree on one beach activity using '
                  'four relevant turns per pupil.',
                  '2. Pupils share their three preferences during the exchange, listen, then nod or point '
                  'before replying.'],
                 ['1. Teacher records three clear personal preferences, four individual relevant turns and '
                  'suitable non-verbal cues.',
                  '2. Pupils hold the conversation independently and place one agreed icon at the end.']],
       'prior': 'Beach options: looking for shells, taking photos, building sandcastles, reading and listening '
                'to music.',
       'diff': 'Support: give help with turn order and one opener. Extend: give a short reason and ask the '
               "partner's view.",
       'materials': 'Original action icons and a simple four-turn partner tracker.',
       'opening': 'Choose one beach icon and have pupils show agreement by nodding.',
       'closure': 'Invite pairs to show the action they agreed on.',
       'titles': ['Activity 1 — Say three preferences', 'Activity 2 — Keep a four-turn conversation going'],
       'objectives': 'Pupils share three beach preferences and take four turns in a partner exchange.',
       'criteria': 'three clear preferences and four relevant turns.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'}})

_Y2_EDITORIAL.update({133: {'pin': '0e1e84fa50be47bfee5611df32d1df389efa4fcdac2f6425951d02805d8d2756',
       'steps': [['1. Teacher models finding a specific answer in a different short sentence and pointing to '
                  'the exact words.',
                  '2. Pupils underline the evidence in the practice sentence and say why it supports their '
                  'choice.'],
                 ["1. Teacher gives five prompts about Mia's companion, her towel colour, shell count, Dad's "
                  'bag and where they sit.',
                  '2. Pupils read for the five details, then reread the shell and seating phrases to '
                  'distinguish rock from umbrella.'],
                 ['1. Teacher checks four of five details and two explanations based on a reread phrase.',
                  '2. Pupils hand in their five answers and point to two phrases reread to resolve the '
                  'meaning.']],
       'prior': 'New paragraph: Mia walks to the beach with Dad. Her towel is orange. She sees two shells near '
                'a rock. Dad carries a blue bag. They sit under an umbrella.',
       'diff': 'Support: reveal one line at a time. Extend: ask a question that can only be answered by '
               'rereading.',
       'materials': 'Original paragraph, two rereading strips and five question cards.',
       'opening': 'Ask pupils what they might bring to the beach.',
       'closure': 'Share the key word from one reread phrase.',
       'titles': ['Activity 1 — Find explicit details in a beach paragraph',
                  'Activity 2 — Reread to check the meaning'],
       'objectives': 'Pupils locate four of five details in a simple beach passage and reread two phrases to '
                     'clarify their meanings.',
       'criteria': 'Four correct specific details and two correct explanations after rereading.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 134: {'pin': 'aa1a25b33a2897440a1e248487fbb1a2932bdeb2a64f068880e500117e857687',
       'steps': [['1. Teacher shows a three-box plan for a new beach note and turns one box into a simple '
                  'sentence.',
                  '2. Pupils select three authentic personal details and put an icon or keyword in each box.'],
                 ['1. Teacher models rereading a first draft, correcting one unclear sentence and preparing '
                  'the final version.',
                  '2. Pupils draft and revise three personal sentences, then say two true statements without '
                  'reading the whole note.'],
                 ['1. Teacher checks for three planned and revised sentences, and two clear personal '
                  'statements spoken aloud.',
                  '2. Pupils submit plan and final copy together and make two brief personal statements to the '
                  'teacher.']],
       'prior': 'A personal beach note can say whom I go with, what I do and what I like.',
       'diff': 'Support: offer two first-person starters. Extend: add a reason to one chosen fact.',
       'materials': 'Three-box planning slips, beach action cards and writing sheets.',
       'opening': 'Show a beach postcard and ask who pupils would go with.',
       'closure': 'Invite one pupil to share a personal beach activity.',
       'titles': ['Activity 1 — Plan personal beach sentences',
                  'Activity 2 — Draft and finish a brief beach note'],
       'objectives': 'Pupils plan, draft and write three simple beach sentences and orally share two personal '
                     'statements.',
       'criteria': 'Three planned and revised simple sentences and two intelligible first-person statements.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 135: {'pin': '983236baea588a0ee797d56d6a8dbb577b03471037922cb05015dd25be9bde5b',
       'steps': [['1. Teacher reads aloud once, showing the beach opening and the final action with pictures.',
                  '2. Pupils choose and name three interesting things, people, places or actions from the '
                  'story.'],
                 ['1. Teacher rereads and asks what fell, where it landed and who brought it back, offering '
                  'picture support.',
                  '2. Pupils answer the three questions after listening and check one detail against the scene '
                  'pictures.'],
                 ['1. Teacher records three named interests separately from answers kite, beside a sandcastle '
                  'and her brother.',
                  '2. Pupils name their choices and respond individually to the narrative questions.']],
       'prior': 'Original story: Hana saw a bright kite on the beach. It fell beside a sandcastle. Her brother '
                'brought it back. They flew it together.',
       'diff': 'Support: give two illustrations per choice. Extend: predict a new ending after assessment.',
       'materials': 'Teacher-read story, three new scene pictures and a story evidence checklist.',
       'opening': 'Show an illustration of a kite high over the beach.',
       'closure': 'Ask pupils which detail they would put in a poster.',
       'titles': ['Activity 1 — Name interesting parts of a story',
                  'Activity 2 — Listen again to answer the story questions'],
       'objectives': 'Pupils name three interesting people, things, actions or places from a short story and '
                     'answer three supported oral questions.',
       'criteria': 'Three relevant named story details and three accurate supported narrative answers.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 136: {'pin': 'd99fb3bdf982652f0b39ff80749beb3416949d5fdd71a6d52825ae9a60dc1323',
       'steps': [['1. Teacher previews story panels and models rereading a practice summary sentence to find '
                  'the main action.',
                  '2. Pupils match that sentence to the event picture and explain which phrase helped.'],
                 ['1. Teacher gives two new printed summaries: a boulder stops the race; the friends choose to '
                  'walk together.',
                  '2. Pupils reread each summary, underline one helpful phrase, then choose the icon that '
                  'shows its main idea.'],
                 ['1. Teacher checks two independent rereading explanations and two whole-sentence main ideas, '
                  'not oral fluency.',
                  '2. Pupils show the phrases they used and submit both main-idea choices.']],
       'prior': 'SB pp.110–111 The top of the hill: racing friends meet a boulder and decide to go on '
                'together.',
       'diff': 'Support: pair print with two clear icons. Extend: explain why a distractor shows only a minor '
               'detail.',
       'materials': 'SB pp.110–111; two teacher-created summary sentences and paired main-idea icons.',
       'opening': 'Look at the hill and predict what could stop the race.',
       'closure': 'Compare what the group wanted at the beginning and end.',
       'titles': ['Activity 1 — Reread to make sense of a story',
                  'Activity 2 — Choose the main idea of each sentence'],
       'objectives': 'Pupils reread two printed sentences to clarify meaning and identify the main idea of '
                     'each.',
       'criteria': 'Two useful rereading explanations and two accurate sentence main ideas.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 137: {'pin': 'd41e997f0b65de077d287baed65ba434359466b5df8351f1d8bf078729e858e9',
       'steps': [['1. Teacher uses the p.111 scene and contrasts the target vowel with one short-vowel '
                  'practice example.',
                  '2. Pupils listen, signal when they hear the long vowel, then reproduce it in one practice '
                  'word.'],
                 ['1. Teacher pronounces feet, seed, deep and green, then sets sound boxes for feet, seed and '
                  'deep.',
                  '2. Pupils repeat the target vowel in each word and tap the first, middle and final phonemes '
                  'in the three short words.'],
                 ['1. Teacher checks four target-vowel responses and three complete sound sequences '
                  'individually.',
                  '2. Pupils say the words and indicate the positions without using letter names.']],
       'prior': 'The phonics illustration on SB p.111 includes words with long /iː/. Original targets: feet, '
                'seed, deep, green.',
       'diff': 'Support: stretch the practice vowel. Extend: locate the long vowel in a new familiar word.',
       'materials': 'SB p.111 phonics scene, four original practice cards and three-box sound strips.',
       'opening': 'Listen for the vowel sound in a word from the illustration.',
       'closure': 'Have pupils contrast one long-vowel word with a short-vowel practice word.',
       'titles': ['Activity 1 — Hear and reproduce long ee', 'Activity 2 — Locate the sounds in three words'],
       'objectives': 'Pupils recognise and reproduce long /iː/ in four words and identify beginning, medial '
                     'and final sounds in three words.',
       'criteria': 'Four accurate target-phoneme responses and three correct sound sequences.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 138: {'pin': '39c44bc7438b7e08eb2a3c467392404e463568ae85ed28db8bb5d433fd16e131',
       'steps': [['1. Teacher reads the book model as a reference and sketches three ideas for a different '
                  'place.',
                  '2. Pupils pick three suitable activity or place details for an original Malaysia beach '
                  'recommendation.'],
                 ['1. Teacher models drafting one new sentence and checking its capital letter and full stop.',
                  '2. Pupils use their plan to draft three sentences and revise punctuation before making a '
                  'readable final copy.'],
                 ['1. Teacher checks the planning-to-writing sequence and initial capitals and full stops on '
                  'all three final sentences.',
                  '2. Pupils submit plan, marked draft and final recommendation.']],
       'prior': 'SB p.112 models a short description of a country. Use original Malaysia beach recommendations '
                'in guided writing.',
       'diff': 'Support: provide an activity word bank. Extend: vary the opening of one sentence.',
       'materials': 'SB p.112 country text; Malaysia beach pictures, three-box plan and writing slips.',
       'opening': 'Name a place pupils could recommend to a visitor.',
       'closure': 'Show the class one punctuation mark that made a sentence clear.',
       'titles': ['Activity 1 — Plan a simple country recommendation',
                  'Activity 2 — Draft and check sentence punctuation'],
       'objectives': 'Pupils plan, draft and write three simple recommendations and use capital letters and '
                     'full stops appropriately.',
       'criteria': 'Three finished sentences supported by a plan and draft, all with accurate capitals and '
                   'full stops.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 139: {'pin': '57c58c7835f34d4eb1a3c8f3c263f056cfbc99113fbec2046bd965be104c3a44',
       'steps': [['1. Teacher models giving a short sequence with a different three-card scene and one '
                  'picture-supported verb.',
                  '2. Pupils place the cards in order and then rehearse a new instruction to a partner.'],
                 ['1. Teacher gives two different three-card combinations and asks pupils to give each '
                  'instruction in sequence.',
                  '2. Pupils give a partner three placement instructions, then carry out two different teacher '
                  'instructions using a fresh mat.'],
                 ['1. Teacher records one intelligible three-step sequence and checks the two supported '
                  'classroom actions separately.',
                  "2. Pupils show the partner's finished arrangement and independently perform the teacher's "
                  'two directions.']],
       'prior': 'SB p.113 shows a beach picture for listen-and-stick and location language.',
       'diff': 'Support: show first/next/last icons. Extend: add a useful position word to one instruction.',
       'materials': 'SB p.113 beach scene, original shell, bucket and kite cards and a simple beach mat.',
       'opening': 'Find the shell, bucket and kite in the p.113 beach scene.',
       'closure': 'Check whether the order of instructions changed where any object ended up.',
       'titles': ['Activity 1 — Give a three-step placement sequence',
                  'Activity 2 — Follow two supported classroom instructions'],
       'objectives': 'Pupils give a short sequence of three basic placement instructions and follow two '
                     'supported classroom instructions.',
       'criteria': 'One intelligible three-step instruction sequence and two appropriate supported actions.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 140: {'pin': '43591682bc1c20fda0e3a11b9adc0daca90c0264cf66d0b6e3f26eb996a9ff94',
       'steps': [['1. Teacher models two original turns and invites pupils to supply a different response.',
                  '2. Pupils select four details and plan an original four-line exchange that fits the scene.'],
                 ['1. Teacher sets up one pair to perform and another to listen; then reverses the roles.',
                  '2. Pupils present four intelligible dialogue lines and listeners record the four details '
                  'actually heard.'],
                 ["1. Teacher checks the dialogue for imagination and coherence; checks each listener's four "
                  "details against the pair's cue card.",
                  '2. Pupils submit a four-line plan and their own listening sheet.']],
       'prior': 'Original scene prompt: two friends plan where to leave their bag, what to fly, the colour of '
                'a towel and when to meet.',
       'diff': 'Support: offer a four-box story strip, not a completed script. Extend: change one detail '
               'before a new performance.',
       'materials': 'Four-line conversation frame with visual cue cards and a separate listening checklist.',
       'opening': 'Choose a beach object that could start a conversation.',
       'closure': 'Share one convincing original response.',
       'titles': ['Activity 1 — Create a short seaside dialogue',
                  'Activity 2 — Listen and capture specific details'],
       'objectives': 'Pupils create a four-line beach dialogue and identify four details heard in a partner '
                     'performance.',
       'criteria': 'four coherent dialogue lines and four accurate listening responses.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 141: {'pin': '3bbbbf1fab819e54d92631e751c7fd122b0cb4bc1701f0690b5be5c43eff0013',
       'steps': [['1. Teacher models listening to a whole sentence with a different practice detail and '
                  'selecting the matching picture choice.',
                  '2. Pupils explain which word or number tells them where to mark.'],
                 ['1. Teacher reads five sentences on boat count, hat colour, bucket colour, towel condition '
                  'and kite location.',
                  '2. Pupils record the five choices and then stretch sun, hat and wet, tapping one counter '
                  'per sound.'],
                 ['1. Teacher checks four of five details and the first, middle and final sounds in three '
                  'separate words.',
                  '2. Pupils submit their listening choices and demonstrate three segmented words, not letter '
                  'names.']],
       'prior': 'Original illustration: two boats, a yellow hat, one red bucket, a wet towel and a kite above '
                'a chair.',
       'diff': 'Support: use one sentence at a time and three large boxes. Extend: replace one initial sound.',
       'materials': 'Teacher-created beach picture, response strip, sound boxes and counters.',
       'opening': 'Ask pupils to guess one beach object from a spoken clue.',
       'closure': 'Show which listening strategy helped keep the five details apart.',
       'titles': ['Activity 1 — Listen for facts about the beach',
                  'Activity 2 — Hear where sounds occur in words'],
       'objectives': 'Pupils identify four of five details in spoken beach sentences and identify beginning, '
                     'medial and final sounds in three familiar words.',
       'criteria': 'Four accurate listening details and three correctly identified sound sequences.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 142: {'pin': 'f8eccf1c6a26e61cb0c095c8dc407ee58f9709cf6bab0b53d75145cd04f70b43',
       'steps': [['1. Teacher models a true first-person statement and a separate spoken description of a '
                  'beach object.',
                  '2. Pupils practise telling the two forms apart and choose three authentic personal '
                  'details.'],
                 ['1. Teacher guides partner sharing, then hands each pupil a concealed beach-object card to '
                  'describe.',
                  '2. Pupils share three facts and describe one object so a partner can point to its matching '
                  'picture.'],
                 ['1. Teacher scores three relevant personal statements and one clear object description '
                  'separately.',
                  '2. Pupils say their personal facts and reveal the object only after the partner chooses.']],
       'prior': 'A pupil can share a name, a favourite beach activity or an ability; an object description '
                'should say what the listener can see.',
       'diff': 'Support: provide first-person and object cues. Extend: ask one optional question after the '
               'evidence.',
       'materials': 'Four original beach-object cards and three personal icon prompts.',
       'opening': 'Show a beach object and ask what it looks like.',
       'closure': 'Have two pupils compare how they described the same object.',
       'titles': ['Activity 1 — Share three real personal facts',
                  'Activity 2 — Describe an object so it can be found'],
       'objectives': 'Pupils give three simple personal statements and describe one beach object using '
                     'suitable words or phrases.',
       'criteria': 'Three relevant personal statements and one clear spoken object description.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 143: {'pin': '2d9369aa5a5b02e765dffb36cab6fb3d7980a83d3342a006d94397b98ba1b7e7',
       'steps': [['1. Teacher models choosing the whole action in an unscored sentence and rejecting a picture '
                  'that captures only one detail.',
                  '2. Pupils read a practice line and show the key phrase that gives the overall meaning.'],
                 ['1. Teacher supplies four new sentences and two deliberately close choices that require the '
                  'pupil to reread.',
                  '2. Pupils choose the main idea for each sentence, then reread two marked phrases to explain '
                  'why a distractor is wrong.'],
                 ['1. Teacher checks at least three correct main ideas and two actual rereading explanations '
                  'separately.',
                  '2. Pupils submit their choices and point to the phrases they reread.']],
       'prior': 'Four new whole ideas: building a castle, finding a shell, flying a kite, sheltering from '
                'rain. Use simple contrasting sentence cards.',
       'diff': 'Support: use only two icon options for the first practice example. Extend: show two facts that '
               'support a main idea.',
       'materials': 'Four original printed beach sentences, two matched and two detail-only picture '
                    'alternatives.',
       'opening': 'Compare a picture of one shell with a whole kite-flying scene.',
       'closure': 'Ask pupils what they do when the first reading is unclear.',
       'titles': ['Activity 1 — Choose what each sentence is mainly about',
                  'Activity 2 — Reread where the meaning is unclear'],
       'objectives': 'Pupils identify three main ideas in four simple printed sentences and reread two phrases '
                     'to clarify meaning.',
       'criteria': 'Three correct sentence main ideas and two useful rereading explanations.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 144: {'pin': 'bc5ef1ec518381d9b5de6b3d6b55fc8c7e1f8accfa2892ed82753793d8efc2a1',
       'steps': [['1. Teacher models hearing and checking a different familiar word, then shows how a full '
                  'sentence begins and ends.',
                  '2. Pupils practise on an unscored example with one missing capital and one missing full '
                  'stop.'],
                 ['1. Teacher dictates sun, hat, bag and sand with picture support and then provides two new '
                  'sentence prompts.',
                  '2. Pupils spell four words without copying and write two short sentences, marking the '
                  'capital and full stop on each.'],
                 ['1. Teacher checks four familiar spellings and both punctuation pairs; records spacing only '
                  'as feedback.',
                  '2. Pupils submit four words and the two final sentences with punctuation marked.']],
       'prior': 'Guided practise uses sun, hat, bag and sand; two independent beach sentence contexts use '
                'these words.',
       'diff': 'Support: repeat only the practice model and use a visual start-stop cue. Extend: add a third '
               'accurately punctuated sentence.',
       'materials': 'Four original picture cues and two short independent sentence strips.',
       'opening': 'Name two things pupils can see in the beach picture.',
       'closure': 'Check one anonymous sentence for its beginning and ending marks.',
       'titles': ['Activity 1 — Spell familiar high-frequency words',
                  'Activity 2 — Check sentence capitals and full stops'],
       'objectives': 'Pupils spell four familiar words in guided writing and use capital letters and full '
                     'stops in two sentences.',
       'criteria': 'Four accurate spellings and two sentences with an appropriate capital and full stop.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'}})

_Y2_EDITORIAL.update({145: {'pin': 'b34ac7e79e7d692971d9e0c77344c41c0fbf241870828139573a9fa8375cead2',
       'steps': [['1. Read the mini-text and model naming one unscored item rather than composing a rhyme.',
                  '2. Pupils note interesting things or actions with three picture tokens.'],
                 ['1. Ask pairs to recall three interests without reading a model answer.',
                  '2. Pupils name three, then cover the printed words and spell kite, bag, hat and sea with '
                  'pictures.'],
                 ['1. Check three named interests and four familiar spellings separately.',
                  '2. Pupils name the interests and hand in their four spellings.']],
       'prior': 'Original text: Zaf sees a kite by a blue bag. He puts his hat beside a shell. His sister runs '
                'to the sea.',
       'diff': 'Preview pictures; extend by naming an interesting action and saying why.',
       'materials': 'Short original text, scene cards, four guide pictures.',
       'opening': 'Guess a beach object from a picture fragment.',
       'closure': 'Share the detail most pupils remembered.',
       'titles': ['Activity 1 — Choose interesting details', 'Activity 2 — Spell words from the text'],
       'objectives': 'Pupils name three interesting things or actions from a short text and spell four '
                     'familiar words in guided writing.',
       'criteria': 'Three relevant named interests and four accurate familiar-word spellings.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 146: {'pin': '467a8908e4e64fc1ddef3402e6641cc9f80f53053ccfbe415947537b58d864b5',
       'steps': [['1. Use p.114 for a weather icon warm-up, then model finding one exact detail in a practice '
                  'sentence.',
                  '2. Pupils underline the short phrase that supports their answer.'],
                 ['1. Give prompts on morning temperature, sunshine, noon cloud, afternoon rain and hat '
                  'colour.',
                  '2. Pupils locate five details, then cover the passage and spell hot, sun, rain and hat with '
                  'visual support.'],
                 ['1. Check four of five text details and all four spellings separately.',
                  '2. Pupils submit the text evidence and the spelling slip.']],
       'prior': 'Original text: At the beach it is hot and sunny in the morning. A cloud comes at noon. It '
                'rains in the afternoon. Amir has a red hat.',
       'diff': 'Use one line at a time; extend with an extra weather clue.',
       'materials': 'SB p.114 weather symbols, new weather text and five questions.',
       'opening': 'Identify the sunny, rainy and cloudy symbols.',
       'closure': 'Show one phrase that reveals a change in weather.',
       'titles': ['Activity 1 — Locate details in a weather text',
                  'Activity 2 — Spell four familiar weather words'],
       'objectives': 'Pupils locate four of five details in a short weather text and spell four familiar '
                     'words.',
       'criteria': 'Four correct reading details and four accurate guided spellings.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 147: {'pin': 'be0430cd35f36666648293659a118d6aa7c2ca4db6c06288bd671af10e23b586',
       'steps': [['1. Model planning one day using a date or day label and a weather picture from a practice '
                  'example.',
                  '2. Pupils choose three weather observations and place one in each plan box.'],
                 ['1. Model adding a missing capital and full stop before writing a clear final version.',
                  '2. Pupils draft one simple sentence per day, then correct and rewrite each sentence.'],
                 ['1. Check three final sentences against the plan and draft; check capitals and stops in all '
                  'three.',
                  '2. Pupils submit their planning strip and original draft alongside the diary.']],
       'prior': 'SB p.115 weather postcards and diary project give the writing model; use an original local '
                'three-day record.',
       'diff': 'Use one sentence starter; extend by adding a suitable simple detail.',
       'materials': 'SB p.115, three weather icons and a draft strip.',
       'opening': 'Look at the weather postcards and say what one picture suggests.',
       'closure': 'Show a corrected sentence and explain one punctuation choice.',
       'titles': ['Activity 1 — Plan a short weather diary', 'Activity 2 — Draft and check punctuation'],
       'objectives': 'Pupils plan, draft and write three diary sentences and use capital letters and full '
                     'stops appropriately.',
       'criteria': 'Three planned and revised sentences with accurate initial capitals and final full stops.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 148: {'pin': 'a3e8db6d2b2423c2e8ee974e5093f151179ab7b57a0bc810ac26dacd34e3d245',
       'steps': [['1. Model how one picture helps resolve a short spoken message in an unscored practice '
                  'scene.',
                  '2. Pupils identify the clue and explain or point to the sensible action.'],
                 ['1. Give three original short action messages with scene clues, then two different classroom '
                  'directions with props.',
                  '2. Pupils choose three intended messages and follow two directions using the supplied icons '
                  'or materials.'],
                 ['1. Record at least two accurate clue-based interpretations and two correctly followed '
                  'directions separately.',
                  '2. Pupils show the relevant clue and demonstrate both requested actions.']],
       'prior': 'SB p.116 shows a beach/ice-cream sequence with a bicycle and helmet; original messages are '
                'separate.',
       'diff': 'Offer two distinct picture options; extend by interpreting a new cue without replay.',
       'materials': 'SB p.116 scene illustrations and three classroom action icons.',
       'opening': 'Choose one picture and guess what a character will do next.',
       'closure': 'Ask pupils which picture clue changed a first guess.',
       'titles': ['Activity 1 — Infer a message from a visual clue',
                  'Activity 2 — Follow supported action instructions'],
       'objectives': 'Pupils use visual clues to interpret three short spoken messages and follow two '
                     'supported classroom instructions.',
       'criteria': 'At least two correct visual-clue interpretations and two correct classroom responses.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 149: {'pin': '6a9f9773cb6e54a4f037ac8522683bac3f53c1ccb3eed35bfa1c2d0b78d86fb2',
       'steps': [['1. Model describing one practice item using a clear object word and one distinguishing '
                  'feature.',
                  '2. Pupils point to the picture that matches the description rather than a preferred item.'],
                 ['1. Give partners different cards so each pupil gives three features or descriptions about '
                  'their objects.',
                  '2. Pupils swap roles, then listen to two new short descriptions and select the exact colour '
                  'or size they hear.'],
                 ['1. Record three intelligible object descriptions and two accurate listening detail choices.',
                  '2. Pupils give their descriptions and mark the two responses individually.']],
       'prior': 'Use two contrast sets: beach ball, bucket, kite; colours and sizes can be changed between '
                'sets.',
       'diff': 'Provide a feature icon bank; extend by describing a similar object without naming it.',
       'materials': 'Three original beach-object cards and two distinct listening choices.',
       'opening': 'Hold up two objects with different shapes.',
       'closure': 'Ask which clue made one object easier to identify.',
       'titles': ['Activity 1 — Describe an object so someone can find it',
                  'Activity 2 — Listen for details in a new description'],
       'objectives': 'Pupils describe three beach objects with suitable words and identify two details from '
                     'supported spoken sentences.',
       'criteria': 'Three clear object descriptions and two accurate listening details.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 150: {'pin': '7c95da6433731b5e795d53497b5b80bf2cbdcdbd0cdd3aab4cd26687402b577e',
       'steps': [["1. Read the four lines with expressive rhythm and model one pause, not the pupils' whole "
                  'turn.',
                  '2. Pupils practise four lines with a partner using picture cues.'],
                 ['1. Reread the rhyme and ask what things or actions pupils found interesting.',
                  '2. Pupils choose and name two details using different pictures, then perform the four '
                  'lines.'],
                 ['1. Record four intelligible expressive lines and two relevant things or actions from the '
                  'rhyme.',
                  '2. Pupils recite and name their choices individually.']],
       'prior': 'Original rhyme: A yellow kite flies high. / A silver fish swims by. / Small shells shine by '
                'the sea. / A wave rolls close to me.',
       'diff': 'Use a gentle clap cue; extend by explaining why a chosen detail interests them.',
       'materials': 'Original rhyme, action pictures and three picture tokens for naming interests.',
       'opening': 'Show a kite picture and tap a steady beat.',
       'closure': 'Share a favourite detail from the rhyme.',
       'titles': ['Activity 1 — Hear and perform a seaside rhyme',
                  'Activity 2 — Name interesting details in a text'],
       'objectives': 'Pupils perform four lines and name two things or actions of interest in the rhyme.',
       'criteria': 'Four intelligible rhythmic lines and two relevant named interests.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 151: {'pin': '32dab08a517e7776cd13ebb23f8bfa60fede97dac8593db1df9ac243b46857e1',
       'steps': [['1. Use one p.117 image as a review cue, then model finding a detail in an unscored practice '
                  'line.',
                  '2. Pupils point to the exact word or phrase that supports their answer.'],
                 ["1. Give four prompts on Sam's action, sister's action, bucket colour and the other item.",
                  '2. Pupils find four printed answers; they then locate kite, bucket, book and sandcastle and '
                  'sort by whether it can be carried.'],
                 ['1. Check the four details and the four dictionary selections/sorts, separating reading from '
                  'dictionary use.',
                  '2. Pupils show one dictionary entry and submit both sets of findings.']],
       'prior': 'SB p.117 is the Unit 9 quiz. New text: Sam builds a sandcastle. His sister paints a kite. '
                'Their father has a blue bucket and a book.',
       'diff': 'Offer alphabet tabs; extend by adding a new word to a clearly named category.',
       'materials': 'SB p.117 quiz pictures; new print strip and a simple picture dictionary.',
       'opening': 'Review the beach pictures on the quiz page.',
       'closure': 'Have one pupil name the category that helped them find a word.',
       'titles': ['Activity 1 — Find details in a printed review text',
                  'Activity 2 — Use a picture dictionary to sort words'],
       'objectives': 'Pupils locate four specific details and use a picture dictionary to find and categorise '
                     'four beach words.',
       'criteria': 'Four accurate reading details and four correctly found and categorised words.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 152: {'pin': 'b7178f05d17af42d97405ec4e97e921467dd9396af8fba6b7f07541fdf56ea62',
       'steps': [['1. Model planning an original quiz question and a full answer with a capital and full stop.',
                  '2. Pupils organise four themes and rehearse one question-answer pair.'],
                 ['1. Guide drafting four short review questions and writing a complete answer below each.',
                  "2. Pupils distinguish the question mark from the answer's full stop, then revise four "
                  'answer sentences and keep the quiz for L153.'],
                 ['1. Check four planned and revised answer sentences for capitals and full stops; keep the '
                  'questions as support.',
                  '2. Pupils hand in the plan, marked draft and four final answer sentences.']],
       'prior': 'Lesson 153 quiz uses four original Unit 9 themes: action, location, weather and object. Score '
                'capitals/full stops in answer sentences.',
       'diff': 'Provide one question and answer frame; extend by adding a fresh themed question.',
       'materials': 'Four theme cards, planning strip and quiz answer sheet.',
       'opening': 'Ask a practice quiz question about a beach activity.',
       'closure': 'Share one punctuation difference between a question and its answer.',
       'titles': ['Activity 1 — Plan the review answer sheet',
                  'Activity 2 — Draft questions and punctuate answers'],
       'objectives': 'Pupils plan, draft and write four review answer sentences and punctuate them with '
                     'capitals and full stops.',
       'criteria': 'Four planned and revised answer sentences with accurate initial capitals and full stops.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 153: {'pin': 'dbdaf0d807cd0712639fa006095029d4f46c6a454285fb33a0ad06828eda6de4',
       'steps': [['1. Model listening for the question word before looking at the picture options.',
                  '2. Pupils practise one supported question and indicate the answer independently.'],
                 ['1. Hold the four-question oral review, then read four different statements about the new '
                  'beach picture.',
                  '2. Pupils answer four questions and record four colour, object, location or number details '
                  'on a separate strip.'],
                 ['1. Check at least three of four supported question answers and at least three of four '
                  'specific details separately.',
                  '2. Pupils hand in both evidence strips before checking team answers.']],
       'prior': 'Use four short questions drafted in L152 and four new details from a teacher-read beach '
                'scene.',
       'diff': 'Offer a picture prompt and one repetition; extend by asking pupils to make a new question.',
       'materials': 'L152 question cards, sheet with visual choices and a new illustration.',
       'opening': 'Recall a practice question from L152.',
       'closure': 'Share one question word that helped the class answer.',
       'titles': ['Activity 1 — Listen to short review questions',
                  'Activity 2 — Pick specific details from statements'],
       'objectives': 'Pupils understand at least three of four supported questions and identify at least three '
                     'of four stated details.',
       'criteria': 'Three accurate supported question answers and three accurate listening details.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 154: {'pin': '9b9877f7c5ffb1ef53f44f3ba7cdfca5e9ee8f33fc71007fa48df9b25fb61111',
       'steps': [['1. Model two distinguishing features and a polite request for a missing card.',
                  '2. Pupils match a practice description to a card without guessing from a label.'],
                 ['1. Give pairs separate cards so three descriptions are needed to build the correct kit.',
                  '2. Pupils describe three objects and use one appropriate request to obtain a missing card '
                  'or help locating it.'],
                 ['1. Listen to three suitable descriptions and record one polite, genuine request per pupil.',
                  '2. Pupils show their combined kit and repeat the request independently if evidence is '
                  'unclear.']],
       'prior': 'One partner holds the object cards and another holds the colours/sizes; both must ask for '
                'what they need.',
       'diff': 'Use a picture feature bank; extend by adding a second request that requires an action.',
       'materials': 'Beach kit cards showing a towel, bottle, bucket, cap and kite; partner tray.',
       'opening': 'Show a beach kit missing one useful item.',
       'closure': 'Ask what help phrase worked well.',
       'titles': ['Activity 1 — Describe objects in a beach kit',
                  'Activity 2 — Ask for help in a real exchange'],
       'objectives': 'Pupils describe three beach objects and use one polite phrase to request help.',
       'criteria': 'Three clear object descriptions and one suitable request for help.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 155: {'pin': 'e093fa394ce0f8306d7f3b233d69a090cb8f7506d9524a678a04db1fa093d988',
       'steps': [['1. Model a steady beat and one expressive line, then show a simple first-person '
                  'introduction and a partner introduction.',
                  '2. Pupils practise the beat and swap a true introductory detail with a partner.'],
                 ['1. Give small groups rehearsal turns before each pupil speaks to an audience.',
                  '2. Pupils introduce themselves and a partner with fixed phrases, then recite four rhyme '
                  'lines intelligibly.'],
                 ['1. Score four rhythmic lines and the two introductions separately; note use of cues.',
                  '2. Each pupil speaks to the group and performs their own four lines.']],
       'prior': 'Original rhyme: We pack our bags today. / We run out to play. / We watch the little boats. / '
                'We wave as one boat floats.',
       'diff': 'Use icons to cue the introductions; extend with one relevant audience question.',
       'materials': 'Four picture cues, an original rhyme strip and partner name/ability prompts.',
       'opening': 'Tap a beat and recall a greeting used in class.',
       'closure': 'Share one line in a clear steady voice.',
       'titles': ['Activity 1 — Rehearse a four-line action rhyme',
                  'Activity 2 — Introduce yourself and a partner'],
       'objectives': 'Pupils recite four expressive rhyme lines and introduce themselves and a partner using '
                     'fixed phrases.',
       'criteria': 'Four intelligible rhythmic lines and one clear introduction of self and partner.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 156: {'pin': '667901326e8698593cf6bcad1bf8cf7a25e02fdeca500e91c861d7c56fba9367',
       'steps': [['1. Model how a practice question asks about what, who or where using one visual clue.',
                  '2. Pupils point to an answer, then hear a second sample without reading it.'],
                 ['1. Read five original sentences: reading at home, cycling at the park, drawing at a desk, '
                  'playing football outside, singing with a friend.',
                  '2. Pupils select the five activity pictures and answer two new supported short questions '
                  'about a different scene.'],
                 ['1. Mark at least four of five details and both question answers separately.',
                  '2. Pupils submit activity choices and respond to the questions individually.']],
       'prior': 'Free-time pictures show a park, home and playground. Two examples distinguish place and '
                'activity.',
       'diff': 'Replay a practice item; extend with a new listening scene.',
       'materials': 'Five original activity scenes and two new question icons.',
       'opening': 'Mime a free-time activity for others to guess.',
       'closure': 'Name one listening clue that indicated a place.',
       'titles': ['Activity 1 — Understand supported questions', 'Activity 2 — Listen for activity details'],
       'objectives': 'Pupils understand two supported short questions and identify four of five details in '
                     'spoken free-time sentences.',
       'criteria': 'Two relevant supported answers and four correct listening detail choices.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 157: {'pin': 'b84c85d9e8dedef5ea13ddc91fa9bab9cfa7693b600089a6e7103e83f37c05d1',
       'steps': [['1. Model describing one practice object by feature and position.',
                  '2. Pupils find it on the card and explain which word helped them choose.'],
                 ['1. Give pupils different room cards and guide three spoken descriptions of three objects.',
                  '2. Pupils use object words and accurate features, then respond to two new supported '
                  'questions about a room picture.'],
                 ['1. Record three intelligible object descriptions and two relevant question answers.',
                  '2. Each pupil describes objects and answers the two prompts without copying the partner.']],
       'prior': 'Use original rooms showing a round clock, a wooden chair and a small lamp; location words '
                'support the descriptions.',
       'diff': 'Use picture and feature cues; extend by contrasting two similar objects.',
       'materials': 'Old house room cards and two original teacher question prompts.',
       'opening': 'Look behind a picture door and name one object.',
       'closure': 'Share a description that identified the correct room.',
       'titles': ['Activity 1 — Describe objects in an old house',
                  'Activity 2 — Respond to two oral questions'],
       'objectives': 'Pupils describe three objects in an old house and answer two simple questions.',
       'criteria': 'three intelligible descriptions and two relevant answers.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 158: {'pin': 'f5fa21b3e7850642ef14511dbb4a7f97bce68328c428a0e36a1d311603629fe7',
       'steps': [['1. Model rereading one practice phrase to decide between two similar clothes pictures.',
                  '2. Pupils circle the key word in print and choose the matching picture.'],
                 ['1. Give four printed clues and ask pupils to verify two matches with a second reading.',
                  '2. Pupils reread phrases, explain the match, then set the text aside and answer two '
                  'supported spoken clothing questions.'],
                 ['1. Check two genuine rereading explanations and two separately answered oral questions.',
                  '2. Pupils show the phrases and respond to the newly spoken questions individually.']],
       'prior': 'New clues in print compare a red shirt, a yellow dress, two black shoes and a blue hat.',
       'diff': 'Offer two contrasting pictures per item; extend by finding an extra phrase that resolves a '
               'close choice.',
       'materials': 'Four printed clue strips, clothing icons and two fresh teacher question cards.',
       'opening': 'Show two similar clothes pictures and ask what differs.',
       'closure': 'Have pupils share a word they used after rereading.',
       'titles': ['Activity 1 — Reread clothing clues', 'Activity 2 — Answer supported spoken questions'],
       'objectives': 'Pupils reread two short clothing phrases to clarify their meanings and understand two '
                     'supported oral questions.',
       'criteria': 'Two explanations based on rereading and two relevant answers to the spoken questions.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 159: {'pin': '1b3deb95d08bf10e10ef538651bffaf72f65cc0c4ccdf84ccfbccaf3e8b3295d',
       'steps': [['1. Model collecting three different robot ideas before writing any full sentences.',
                  '2. Pupils label one feature, movement and job from their own robot idea.'],
                 ['1. Model editing a lower-case starting letter and missing stop in a separate practice text.',
                  '2. Pupils draft three sentences from their planner and revise before writing a clean final '
                  'description.'],
                 ['1. Check three finished sentences against the planner and mark each capital and full stop '
                  'separately.',
                  '2. Pupils hand in all three evidence stages and identify one real correction.']],
       'prior': 'Use a robot design strip with a body feature, a movement and a job.',
       'diff': 'Use an icon organiser; extend by adding one new feature with accurate punctuation.',
       'materials': 'Three-column robot planner, two practice error cards and a writing strip.',
       'opening': 'Name one useful job a robot could do.',
       'closure': 'Share one edit that made a sentence clearer.',
       'titles': ['Activity 1 — Plan a useful robot', 'Activity 2 — Revise sentences for capitals and stops'],
       'objectives': 'Pupils plan, draft and write three robot sentences using capital letters and full stops '
                     'appropriately.',
       'criteria': 'Three finished sentences supported by a plan and draft, with correct capital letters and '
                   'full stops.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'},
 160: {'pin': 'a77725327213861678accffe73e21a2c44744d98f8c6c68fe7f1d999b65ae001',
       'steps': [['1. Model a fixed phrase for self and one for introducing another person, using a true '
                  'detail.',
                  "2. Pupils collect their partner's name and practise in front of one pair."],
                 ['1. Model rhythm on one prepared line, then let pairs rehearse the whole original rhyme '
                  'privately.',
                  '2. Each pupil introduces themselves and the partner to a small audience and performs four '
                  'lines.'],
                 ['1. Record both introductions and four intelligible rhythmic lines independently rather than '
                  'scoring a group chorus.',
                  '2. Pupils speak to the audience and then recite, taking turns to listen.']],
       'prior': 'Original rhyme: Here is our beach today. / We watch the waves at play. / We see the boats go '
                'by. / We wave and say goodbye.',
       'diff': 'Use visual prompts, not a whole speech; extend by responding to a simple audience greeting.',
       'materials': 'Partner cue cards, four original rhyme pictures and a speaking checklist.',
       'opening': 'Greet the group and find one familiar beach picture.',
       'closure': 'End with a clear, expressive reading of the last line.',
       'titles': ['Activity 1 — Introduce self and partner', 'Activity 2 — Perform the final rhyme'],
       'objectives': 'Pupils introduce themselves and a partner using fixed phrases, then perform four lines '
                     'of a teacher-created beach rhyme with expression.',
       'criteria': 'A clear self-and-partner introduction and four intelligible expressive rhyme lines.',
       'reflection': '____ pupils met the criteria. ____ pupils need further support. Follow-up: '
                     '____________________.'}})

def _parse(native, year, *, lesson=None):
    try:
        from docx import Document
        from docx.opc.exceptions import PackageNotFoundError
        from docx.oxml.ns import qn
        from lxml.etree import XMLSyntaxError
    except ImportError as exc:
        raise ValueError("Native Word layout parser unavailable") from exc
    try:
        d=Document(BytesIO(native))
    except (BadZipFile, PackageNotFoundError, XMLSyntaxError) as exc:
        raise ValueError("Unsupported native Word package") from exc
    if year == 2 and lesson in _Y2_EDITORIAL and len(d.tables) == 4:
        return _parse_reviewed_y2_grid(d, lesson)
    ignored=(qn("w:tbl"),qn("w:sectPr"),qn("w:p"))
    if len(d.tables)!=3 or any(x.tag not in ignored for x in d.element.body):
        raise ValueError("Unknown native RPH table structure")
    opaque={qn("w:"+name) for name in ("hyperlink","drawing","object","sdt","fldSimple")}
    if any(e.tag in opaque for e in d.element.body.iter()):
        raise ValueError("Native lesson has content that cannot be moved losslessly")
    free=[p.text.strip() for p in d.paragraphs if p.text.strip()]
    if free!=["DAILY LESSON PLAN"]:
        raise ValueError("Unexpected native content outside the tables")
    info,activities,footer=d.tables
    head=_pairs(info.rows)
    if not _META.issubset(head) or not (set(head)-_META).issubset(set(_MAP)|set(_MAP.values())):
        raise ValueError("Unknown English metadata labels")
    if not re.fullmatch(rf"(?i)(?:Year|Tahun)\s+{year}",head["Year / Form"].strip()):
        raise ValueError("Native RPH year mismatch")
    if head["Subject"].strip().casefold() not in ("english","english language","english language sk","bahasa inggeris"):
        raise ValueError("Native RPH subject mismatch")
    if len(activities.rows)!=4 or tuple(c.text.strip() for c in activities.rows[0].cells) not in (
            ("Phase","Teaching and Learning Activities","Notes"),
            ("Phase / Time","Teaching and Learning Activities","Notes")):
        raise ValueError("Unknown native teaching activities table")
    phases=[]
    for row,label in zip(activities.rows[1:],_PHASES):
        if len(row.cells)!=3 or not row.cells[0].text.startswith(label):
            raise ValueError("Unrecognised native phase label")
        phases.append({"label":row.cells[0].text,"activity":row.cells[1].text,"notes":row.cells[2].text})
    tail=_pairs(footer.rows)
    if tuple(tail)!=_FOOTER:
        raise ValueError("Unknown native reflection")
    header={}
    for key,value in head.items():
        key=_MAP.get(key,key)
        if key in header:
            raise ValueError("Conflicting native value")
        header[key]=value
    return {
        "header":[{"label":key,"value":value} for key,value in header.items()],
        "phases":phases,
        "footer":[{"label":k,"value":v} for k,v in tail.items()],
    }

_Y6_DUPLICATE = re.compile(
    r"[ \t]*(?:\*\*)?Teacher reflection:(?:\*\*)?[ \t]+"
    r"____ / ____ pupils met the objective; follow-up: ____________________[ \t]*"
)
_Y6_GENERIC_REFLECTION = "____ / ____ pupils met the objective; follow-up: ____________________"
_Y6_EDITOR_NOTE = (
    " The RPT 2027 source sheet was corrected for the earlier erroneous "
    "*Messing About* reference; the published PDF requires regeneration."
)
_Y6_CLASS_LABELS = ("Class", "Date", "Day", "Time", "Number of Pupils")


def _clean_y6(layout, lesson, note):
    head = {item["label"]: item for item in layout["header"]}
    for label in _Y6_CLASS_LABELS:
        field = head[label]
        if re.fullmatch(r"[\s_—–-]*", field["value"]):
            field["value"] = ""
    support, reflection = layout["footer"]
    lines = support["value"].split("\n")
    lines = [line for line in lines if not _Y6_DUPLICATE.fullmatch(line)]
    if lesson in (15, 21):
        for index, line in enumerate(lines):
            if (line.lstrip("* ").startswith("Source: Official KPM Primary Year 6 SK SOW, Lesson " + str(lesson))
                    and line.endswith(_Y6_EDITOR_NOTE)):
                lines[index] = line.removesuffix(_Y6_EDITOR_NOTE)
    support["value"] = "\n".join(lines).strip("\n")
    if note:
        reflection["value"] = note
        return
    if reflection["value"].strip() not in ("", "—", _Y6_GENERIC_REFLECTION):
        return
    criteria = head["Success Criteria"]["value"].strip()
    if not criteria or criteria in ("—", "-"):
        return
    reflection["value"] = (
        "Success criteria: " + criteria + "\n"
        "Pupils who met the criteria:     /     \n"
        "Pupils who need further support:     •     Follow-up: "
    )


def _y6_print_spacing(word):
    """Recover vertical space without shrinking type or changing table content."""
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt

    word.seek(0)
    doc = Document(word)
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Cm(0.9)
    doc.paragraphs[0].paragraph_format.space_after = Pt(5)
    for table in doc.tables:
        margins = table._tbl.tblPr.find(qn("w:tblCellMar"))
        for edge in ("top", "bottom"):
            margins.find(qn("w:" + edge)).set(qn("w:w"), "12")
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.space_after = Pt(0.5)
    out = BytesIO()
    doc.save(out)
    return out


def reformat(native, selected):
    if not applicable(selected):
        raise ValueError("Native English RPH design not enabled")
    selection = str(selected.get("selection") or "")
    position = re.fullmatch(r"e-2-(\d{3})", selection)
    lesson = int(position[1]) if position else None
    pilot = lesson in _Y2_EDITORIAL
    layout=_parse(native,selected["year"],lesson=lesson if pilot else None)
    note = selected.get("teacher", {}).get("reflection")
    if pilot and note:
        layout["footer"][-1]["value"] = note
    y6 = re.fullmatch(r"e-6-(\d{3})", selection) if selected["year"] == 6 else None
    reviewed_y6 = y6 and 1 <= int(y6[1]) <= 160 and selected.get("lesson") == int(y6[1])
    if reviewed_y6:
        _clean_y6(layout, int(y6[1]), note)
    data={**selected,"telegram_layout":layout,"keep_native_labels":True}
    out=BytesIO()
    render_word(data,out)
    if reviewed_y6:
        out = _y6_print_spacing(out)
    from web.rph_subject_palette import recolor_rph
    return BytesIO(recolor_rph(out.getvalue(), "ENGLISH", ("F2EAF6", "E7EFF7")))
