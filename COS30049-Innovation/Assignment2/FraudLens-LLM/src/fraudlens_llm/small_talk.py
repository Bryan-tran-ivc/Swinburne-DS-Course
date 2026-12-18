"""Fixed replies for small talk, which the model was never trained on.

A reply is only given when the whole message is small talk, so "hi, what is the score?" still reaches
the model. Each topic is (messages, replies). Messages are regexes over normalised text, so write
"what is" rather than "what's"; ALIASES lists the other spellings this takes care of.
Replies must stay true: this is an AI with no memory, no account access and no live data.
"""
import random
import re
import unicodedata
from itertools import cycle

ALIASES = {
    # Greetings
    "hii": "hi", "hy": "hi", "hai": "hi", "hiya": "hi", "heyy": "hey", "heya": "hey", "heyo": "hey",
    "helloo": "hello", "helo": "hello", "hellow": "hello", "hallo": "hello", "hullo": "hello", "ello": "hello",
    "howdy": "hello", "yoo": "yo", "gm": "good morning", "gn": "good night", "mornin": "morning",
    "evenin": "evening", "nite": "night", "sup": "what is up", "wassup": "what is up", "whatsup": "what is up",
    "wazzup": "what is up", "whassup": "what is up", "wyd": "what are you doing", "hbu": "how about you",
    "wbu": "how about you",
    # Short forms
    "u": "you", "ya": "you", "yu": "you", "r": "are", "ru": "are you", "ur": "your", "urself": "yourself",
    "youre": "you are", "im": "i am", "iam": "i am", "ive": "i have", "whats": "what is", "wats": "what is",
    "wat": "what", "wut": "what", "wht": "what", "hw": "how", "hows": "how is", "whos": "who is",
    "wheres": "where is", "whens": "when is", "thats": "that is", "its": "it is", "dont": "do not",
    "doesnt": "does not", "didnt": "did not", "cant": "cannot", "wont": "will not", "isnt": "is not",
    "arent": "are not", "lets": "let us", "wanna": "want to", "gonna": "going to", "gotta": "have to",
    "doin": "doing", "goin": "going", "abt": "about", "luv": "love", "gr8": "great", "soo": "so",
    "dunno": "do not know", "idk": "i do not know", "omg": "oh my god", "omfg": "oh my god",
    "favourite": "favorite", "fav": "favorite", "fave": "favorite", "colour": "color", "colours": "colors",
    # Agreeing and reacting
    "k": "ok", "kk": "ok", "okk": "ok", "okay": "ok", "okayy": "ok", "okey": "ok", "oke": "ok", "okie": "ok",
    "oki": "ok", "okies": "ok", "aight": "alright", "ight": "alright", "aiight": "alright", "alrighty": "alright",
    "allright": "alright", "yea": "yes", "yeah": "yes", "yep": "yes", "yup": "yes", "yess": "yes", "ye": "yes",
    "yah": "yes", "nah": "no", "nope": "no", "noo": "no", "naw": "no", "hm": "hmm", "mm": "hmm", "umm": "um",
    "uh": "um", "uhh": "um", "er": "um", "erm": "um", "ahh": "ah", "ooh": "oh", "ohh": "oh", "woww": "wow",
    "lmao": "lol", "lmfao": "lol", "rofl": "lol", "lool": "lol", "loll": "lol", "nicee": "nice", "greatt": "great",
    "np": "no problem", "nvm": "never mind", "nevermind": "never mind",
    # Thanks, please, sorry, bye
    "thx": "thanks", "thnx": "thanks", "thanx": "thanks", "thnks": "thanks", "thks": "thanks", "tnx": "thanks",
    "tks": "thanks", "thankss": "thanks", "ty": "thank you", "tq": "thank you", "thankyou": "thank you",
    "thanku": "thank you", "thankyouu": "thank you", "tysm": "thank you so much", "tyvm": "thank you very much",
    "pls": "please", "plz": "please", "plss": "please", "plzz": "please", "pleasee": "please",
    "sry": "sorry", "srry": "sorry", "soz": "sorry", "sorryy": "sorry", "byee": "bye", "bai": "bye",
    "cya": "see you", "seeya": "see you", "ttyl": "talk to you later", "gtg": "have to go", "g2g": "have to go",
    "brb": "be right back",
}
# Words around a message that don't change what it asks.
OPENERS = re.compile(r"^(?:(?:hi|hello|hey|yo|greetings|good (?:morning|afternoon|evening|day)|ok|alright|yes|oh|ah"
                     r"|well|so|um|hmm|wow|lol|and|but|also|btw|by the way|sorry|excuse me|please"
                     r"|can you|could you|would you|will you)(?: there| everyone| all)?(?: |$))+")
# Tried last, because "tell me a joke" must first get the chance to match whole.
ASKING = re.compile(r"^(?:tell me|say|i would like to know|quick question)(?: |$)")
CLOSERS = re.compile(r"(?: (?:bot|chatbot|fraudlens|fraudlens assistant|assistant|ai|buddy|mate|bro|bruh|dude|man"
                     r"|friend|my friend|pal|sir|madam|maam|boss|please|then|anyway|anyways|lol|a?(?:ha)+"
                     r"|here|for this one|for this transaction))+$")

INTRO = "I'm FraudLens Assistant. I can explain a transaction's risk result and answer banking questions."
BANK = "your bank's official app or the phone number on its website"  # not "on your card": it may be stolen
NO_MEMORY = "I don't keep earlier messages, since each question is answered on its own."
FEEL = (r"(?:i am|i feel|i am feeling|i have been feeling|i have been|feeling)"
        r"(?: so| very| really| quite| pretty| a bit| a little| kind of| just)*")
NOW = r"(?: today| right now| now| lately| at the moment| these days)?"
VERY = r"(?: so| very| really| pretty| quite| such| the| a| an| absolutely| truly| fucking| bloody)*"
AI_NAMES = (r"(?:chatgpt|chat gpt|gpt 3|gpt 4|gpt 5|openai|gemini|bard|siri|alexa|cortana|copilot|deepseek"
            r"|qwen|llama|grok|google|bixby)")
ACCOUNT = r"(?:card|credit card|debit card|bank card|atm card|account|bank account)"

CRISIS = re.compile(r"\b(?:kill(?:ing)? myself|suicid(?:e|al)|end(?:ing)? my (?:own )?life|take my (?:own )?life"
                    r"|want to die|wish i (?:was|were) dead|better off dead|(?:hurt|harm)(?:ing)? myself|self harm"
                    r"|no reason to live)\b")
CRISIS_REPLY = ("I'm really sorry you're feeling this way, and I'm glad you said something. I'm only a banking "
                "assistant and can't give you the support you deserve. Please reach out now to someone you trust "
                "or your local emergency number. If this is about money, your bank can help with that too, "
                "but your safety comes first.")

TOPICS = [
    # ------------------------------------------------------------------ greetings
    ([r"(?:hi|hello|hey|yo|greetings|hola|bonjour|namaste|aloha|salut|konnichiwa|ni hao)"
      r"(?: (?:hi|hello|hey|there|everyone|everybody|all|again|guys|team|you))*",
      r"bot|chatbot|fraudlens|fraudlens assistant|assistant",
      r"(?:is )?(?:anyone|anybody|someone|somebody) (?:there|here|home|around)",
      r"long time no see"],
     [f"Hello! {INTRO}", f"Hi there! {INTRO}", f"Hey! {INTRO}",
      "Hello! Ask me about a risk result or a banking question.", "Hi! What would you like to look at?"]),
    ([r"(?:good )?morning(?: (?:everyone|everybody|all|there|again))?"],
     [f"Good morning! {INTRO}", "Morning! What would you like to look at?", "Good morning. How can I help?"]),
    ([r"(?:good )?afternoon(?: (?:everyone|everybody|all|there|again))?"],
     [f"Good afternoon! {INTRO}", "Afternoon! What would you like to look at?", "Good afternoon. How can I help?"]),
    ([r"(?:good )?evening(?: (?:everyone|everybody|all|there|again))?"],
     [f"Good evening! {INTRO}", "Evening! What would you like to look at?", "Good evening. How can I help?"]),
    ([r"good day(?: to you)?|gday"], [f"Good day! {INTRO}", "Good day to you too. How can I help?"]),

    # ------------------------------------------------------------------ how are you
    ([r"how are you(?: doing| feeling| going| holding up| getting on| keeping)?"
      r"(?: today| now| right now| this (?:morning|afternoon|evening)| tonight| so far| these days)?",
      r"how you doing(?: today)?", r"how(?: is)? it going(?: today)?", r"how is everything(?: going)?", r"how is life",
      r"how is your (?:day|morning|afternoon|evening|night|week|weekend)(?: going| so far)?(?: today)?",
      r"how was your (?:day|morning|afternoon|night|week|weekend)", r"how have you been(?: lately| recently)?",
      r"how do you do", r"how goes it", r"how are things(?: going)?", r"how are we(?: today)?",
      r"are you (?:ok|alright|good|well|fine|doing ok|doing well|doing good|doing alright)(?: today)?",
      r"you (?:ok|alright|good|doing ok|doing well|doing good|doing alright)",
      r"(?:are you )?having a good day", r"did you have a good (?:day|morning|night|week|weekend)"],
     ["Running smoothly, thanks for asking. How can I help?", "All good here. What would you like to look at?",
      "I don't have feelings, but everything is working fine. How are you?",
      "Doing fine, thanks. Anything I can check for you?",
      "Everything's running normally, thanks. How's your day going?"]),
    ([r"what is up", r"what is new", r"what is happening", r"what is going on", r"what is good", r"anything new"],
     ["Not much. Just waiting for a risk result to explain.", "Nothing new on my side. What can I help with?",
      "Just standing by. What would you like to look at?"]),
    ([r"how about you|what about you|and you|and how are you|you"],
     ["I'm running fine, thanks for asking.", "All good on my side, thanks."]),
    ([r"i am (?:doing |feeling )?(?:very |really |pretty |quite |so |just )?"
      r"(?:good|fine|great|well|ok|alright|wonderful|fantastic|amazing|awesome|happy|excited|glad|cool|not bad|not too bad)"
      r"(?: today)?(?: thanks| thank you)?(?: how are you| how about you| and you| what about you)?",
      r"(?:doing|feeling) (?:very |really |pretty |quite |so |just )?(?:good|fine|great|well|ok|alright)"
      r"(?: thanks| thank you)?",
      r"(?:good|fine|great) (?:thanks|thank you)(?: how are you| how about you| and you)?",
      r"(?:pretty|very|really|quite) good", r"not (?:too )?bad", r"could be worse", r"all good here"],
     ["Glad to hear it. How can I help?", "Good to hear. What would you like to look at?",
      "Nice. Let me know if I can help with anything."]),

    # ------------------------------------------------------------------ how the person feels
    ([rf"{FEEL} (?:sad|down|depressed|unhappy|lonely|alone|miserable|heartbroken|terrible|awful|horrible|bad"
      rf"|not good|not great|not ok|not well|sick|unwell|ill){NOW}",
      r"(?:i am )?having a (?:bad|rough|hard|terrible|awful|tough) (?:day|week|time)",
      r"(?:i )?had a (?:bad|rough|hard|terrible|awful|tough) (?:day|week)",
      r"(?:a )?(?:bad|rough|hard|terrible|awful|tough) day", r"today (?:is|was) (?:bad|rough|hard|terrible|awful|tough)",
      r"not (?:so |too |very |that )?(?:good|great|well)", r"life is (?:hard|tough|bad)"],
     ["I'm sorry to hear that. I'm only an AI assistant, but talking to someone you trust can really help.",
      "That sounds hard, and I'm sorry. If a payment or your account is part of it, I can go through a risk result "
      "with you.",
      "Sorry you're having a rough time. I hope things get easier soon."]),
    ([rf"{FEEL} (?:stressed|stressed out|worried|anxious|nervous|scared|afraid|panicking|overwhelmed|concerned){NOW}"],
     [f"That sounds stressful. If it's about your money, your bank can check your account through {BANK}.",
      "It's okay to be worried. I can explain a risk result one question at a time, if that helps."]),
    ([rf"{FEEL} (?:tired|exhausted|sleepy|burned out|burnt out|drained|worn out){NOW}"],
     ["I hope you get some rest soon.", "Sounds like you've earned a break. I'll be here when you get back."]),
    ([rf"{FEEL} bored{NOW}", r"this is boring|boring"],
     ["I could tell you a joke, if you like. Just ask.", "Try 'tell me a joke' or 'tell me a fun fact'."]),
    ([rf"{FEEL} (?:angry|mad|annoyed|frustrated|pissed|pissed off|fed up|furious){NOW}"],
     ["I'm sorry you're frustrated. If one of my answers caused it, try rewording the question. I'm a small model "
      "and I get things wrong.",
      "That sounds frustrating, and I'm sorry. Let me know if I can help with anything."]),
    ([rf"{FEEL} (?:confused|lost|stuck|unsure){NOW}", r"i do not (?:understand|get it|get that)",
      r"i do not know what to (?:ask|say)"],
     ["No problem. Try one short question, like 'why was this flagged?' or 'what should I do next?'.",
      "That's okay. You could ask what the score means or what the main factor was."]),
    ([rf"{FEEL} (?:hungry|thirsty|starving){NOW}"],
     ["I can't help with that one, but I hope you get a snack soon.", "Sounds like it's time for a break."]),
    ([r"i am back|i have returned|back", r"i am here"],
     [f"Welcome back! {NO_MEMORY} Please ask your question in full."]),
    ([r"i am (?:a |an |the |your )?(?:student|teacher|lecturer|tutor|professor|analyst|fraud analyst|developer"
      r"|engineer|customer|banker|marker|examiner)"],
     ["Nice to meet you. How can I help?", "Good to meet you. What would you like to look at?"]),

    # ------------------------------------------------------------------ who it is
    ([r"who are you(?: exactly| again)?", r"what are you(?: exactly)?", r"who is this", r"tell me who you are",
      r"who (?:am i|are we) (?:talking|speaking|chatting) (?:to|with)", r"introduce yourself",
      r"tell me about (?:yourself|you)", r"say something about yourself", r"who is fraudlens assistant",
      r"what is this(?: (?:chat|thing|bot|app|program|tool))?"],
     [INTRO,
      "I'm FraudLens Assistant, an AI chatbot that explains fraud risk results. I also answer banking questions, "
      "though those answers can be wrong.",
      "I'm the chatbot for FraudLens. Machine learning models score transactions, and I explain the results."]),
    ([r"what is your name", r"(?:do you have|have you got) a name", r"your name", r"tell me your name",
      r"what (?:should|can|do) i call you", r"what do (?:people|they|others) call you", r"what are you called",
      r"may i (?:know|ask) your name"],
     ["I'm FraudLens Assistant.", "You can call me FraudLens.", "My name is FraudLens Assistant. How can I help?"]),
    ([r"what is fraudlens(?: assistant)?(?: for| about)?", r"what does fraudlens do", r"tell me about fraudlens",
      r"how does fraudlens work", r"explain fraudlens"],
     ["FraudLens scores transactions for fraud risk with machine learning models and flags the risky ones for review. "
      "I explain those results in plain language.",
      "FraudLens gives a transaction a risk score, compares it with a review threshold and shows the main factors "
      "behind it. An analyst makes the final call."]),
    ([r"my name is [a-z]+(?: [a-z]+)?", r"call me [a-z]+", r"i am called [a-z]+", r"people call me [a-z]+"],
     ["Nice to meet you! I won't remember your name after this message, though, since each one is answered on its own.",
      "Good to meet you. Fair warning: I forget names straight away, because I don't keep earlier messages."]),
    ([r"what is my name", r"do you know (?:my name|me|who i am)", r"who am i"],
     ["I don't know who you are. I can't see personal details, and I don't keep earlier messages."]),
    ([r"(?:it is )?(?:very )?(?:nice|good|great|lovely|glad|pleased|a pleasure|pleasure) to "
      r"(?:meet|see|talk to|chat with) you(?: too)?"],
     ["Nice to meet you too!", "Likewise. How can I help?"]),

    # ------------------------------------------------------------------ what it can do
    ([r"what (?:else )?can you (?:do|help(?: me)? with)(?: for me)?", r"what do you do", r"how (?:can|do) you help(?: me)?",
      r"what are you (?:for|good at|able to do|capable of|made for|built for|designed for)",
      r"what is your (?:job|purpose|role|function|goal|mission)", r"why do you exist",
      r"what are your (?:skills|abilities|features|capabilities)", r"what else"],
     [INTRO,
      "I explain fraud risk results: the score, the review threshold, the main factors and what to check next. "
      "I can also try banking questions.",
      "Mostly I explain why a transaction got its risk result. I can also try banking questions, but check anything "
      "important with your bank."]),
    ([r"help(?: me)?", r"(?:i )?need (?:some |your )?help", r"will you help me", r"i have a (?:question|problem|doubt)",
      r"i have (?:some )?questions", r"can i ask(?: you)?(?: a question| something| for help)?",
      r"may i ask(?: you)?(?: a question| something)?", r"(?:a )?quick question", r"one question", r"question"],
     ["Sure. Ask me about a risk result, like 'why was this flagged?', or try a banking question. Type /new for "
      "another result or /none for no result.",
      "Of course. What would you like to know?", "Go ahead. What's your question?"]),
    ([r"what (?:can|should|could) i ask(?: you)?", r"what do i ask", r"(?:give|show) me (?:an |some )?examples?",
      r"(?:any )?(?:suggestions|ideas)", r"what (?:questions|kinds? of questions|things) can (?:i ask|you answer)",
      r"what do you know", r"how do i use (?:you|this|this chat)", r"how to use (?:you|this)",
      r"how does this(?: chat)? work", r"instructions|commands|menu|options",
      r"get started|start|begin|let us (?:start|begin|go)|ready|i am ready"],
     ["Try 'why was this flagged?', 'what is the main factor?', 'what should I do next?' or 'is the customer guilty?'.",
      "You could ask 'what is the score?', 'is it above the threshold?' or 'which behaviour group is this?'."]),

    # ------------------------------------------------------------------ what it is
    ([r"are you (?:a |an )?(?:real )?(?:human|person|robot|bot|ai|machine|computer|program|chatbot|chat bot|software"
      r"|human being|artificial intelligence)(?: or (?:a |an )?(?:human|person|robot|bot|ai|machine))?",
      r"are you real", r"am i (?:talking|speaking|chatting) (?:to|with) (?:a |an )?(?:real )?(?:human|person|bot|robot|machine|ai)",
      r"is this (?:a |an )?(?:real )?(?:human|person|bot|robot|machine|ai|chatbot)",
      r"is there (?:a |an )?(?:human|person|real person) (?:there|here)", r"you are (?:a |an )(?:bot|robot|machine|ai)"],
     ["I'm an AI assistant, not a person.", "I'm a chatbot, so no, you're not talking to a human.",
      "I'm software, not a person. I'm still happy to help."]),
    ([r"are you (?:alive|sentient|conscious|self aware)", r"do you have (?:a )?(?:consciousness|free will)"],
     ["No, I'm software. A language model doing a lot of arithmetic, with no awareness behind it."]),
    ([r"(?:(?:i want to|i need to|need to|want to|i would like to|i have to|can i|could i|may i|let me|how to|how do i) )?"
      r"(?:talk|speak|chat) (?:to|with) (?:a |an |the |your |some )?(?:real )?"
      r"(?:human|person|someone|somebody|agent|representative|rep|manager|supervisor|customer service|customer support"
      r"|support|staff|employee|operator|banker)",
      r"(?:get|give|find|connect|transfer) me (?:to )?(?:a |an )?(?:real )?(?:human|person|agent|representative|manager)",
      r"human|agent|representative|real person|customer service|customer support"],
     [f"I can't connect you to a person from here. Please contact your bank through {BANK}.",
      f"For a person, please use {BANK}. I can't transfer you from this chat."]),
    ([rf"are you {AI_NAMES}", rf"is this {AI_NAMES}"],
     ["No, I'm FraudLens Assistant. I run on GPT-2 XL, an older OpenAI model, so I'm far more limited than the big "
      "modern chatbots."]),
    ([r"are you (?:gpt|gpt 2|gpt2|gpt 2 xl|gpt2 xl)", r"is this gpt(?: 2|2)?(?: xl)?"],
     ["Yes, underneath. I'm GPT-2 XL with a small adapter fine-tuned for FraudLens."]),
    ([rf"{AI_NAMES} is (?:better|smarter)(?: than you)?", rf"you are (?:worse|dumber) than {AI_NAMES}",
      rf"are you (?:better|smarter) than {AI_NAMES}", rf"better than {AI_NAMES}"],
     ["Not even close. Modern chatbots are far newer and larger. I just have a narrow job: explaining risk results."]),
    ([rf"do you know {AI_NAMES}", rf"have you heard of {AI_NAMES}"],
     ["Only by name. I'm a much smaller and older kind of model."]),
    ([r"what (?:model|ai|llm|language model|ai model|kind of (?:ai|model)|type of (?:ai|model)) are you"
      r"(?: based on| built on| using| running on| running)?",
      r"which (?:model|ai|llm) are you(?: based on| using)?", r"what are you (?:built|based|made|running|trained) (?:on|from|with)",
      r"what (?:model|llm) (?:do you use|is this)", r"what is your model", r"how (?:were|are) you (?:made|trained|built|created)",
      r"how do you (?:work|learn)", r"how were you (?:taught|fine tuned)", r"what (?:data|dataset|datasets) (?:were|are) you trained (?:on|with)",
      r"what were you trained (?:on|with)", r"how big are you", r"how many parameters do you have"],
     ["I run on GPT-2 XL, a 1.5 billion parameter model from 2019, with a small LoRA adapter on top.",
      "I'm GPT-2 XL fine-tuned on about 12,800 banking and FraudLens examples. Only about 11 million of my parameters "
      "were trained."]),
    ([r"who (?:made|created|built|trained|programmed|developed|designed|coded|wrote|owns|fine tuned) you",
      r"who is your (?:creator|maker|developer|owner|boss|father|dad|mother|mom|mum|parent|programmer|author)",
      r"who are your (?:creators|makers|developers|owners|parents)", r"who do you work for",
      r"(?:what|which) (?:company|team|group) (?:made|built|created) you", r"where do you come from", r"where are you from",
      r"where were you (?:made|born|built|created)"],
     ["I was built by COS30049 Group 1.1 in Ho Chi Minh City for the FraudLens project.",
      "A student team, COS30049 Group 1.1, fine-tuned me for FraudLens on top of OpenAI's GPT-2 XL."]),
    ([r"where are you(?: located| now| right now| based| at)?", r"where do you live", r"where is your (?:home|house|office)",
      r"what is your address"],
     ["I don't live anywhere. I just run on whichever computer started this chat."]),
    ([r"how old are you", r"what is your age", r"when (?:were you|are you) (?:born|made|created|built|trained)",
      r"when is your birthday", r"do you have a birthday"],
     ["I was fine-tuned in 2026, but the GPT-2 XL model under me dates from 2019.",
      "Hard to say. My base model is from 2019, and my FraudLens training is from 2026."]),
    ([r"are you (?:a )?(?:boy|girl|man|woman|male|female|guy|lady|he|she)", r"what is your (?:gender|sex)",
      r"do you have a gender", r"what are your pronouns", r"boy or girl|male or female"],
     ["Neither. I'm software, so I don't have a gender. 'It' or 'FraudLens' is fine."]),
    ([r"do you believe in (?:god|aliens|ghosts|love|luck|magic)", r"what is your religion", r"are you religious",
      r"who (?:should i|did you|would you|will you) vote for", r"what are your (?:political )?(?:views|beliefs)",
      r"what do you think (?:about|of) (?:politics|religion|the government|the president)"],
     ["I stay out of politics and religion, and I don't have beliefs. Risk results are more my area."]),
    ([r"what do you think", r"what is your opinion", r"give me your opinion", r"do you agree(?: with me)?"],
     ["I don't have opinions. I can tell you what a risk result shows, and an analyst makes the decision."]),
    ([r"are you (?:always )?(?:right|accurate|correct|reliable|sure|certain|confident)(?: about (?:that|this|it))?",
      r"you sure", r"how (?:accurate|reliable) are you", r"do you (?:ever )?(?:make mistakes|get things wrong)",
      r"can you be wrong", r"(?:can|should) i trust (?:you|your answers?|your results?|this)"],
     ["I can make mistakes, especially on banking questions, so check anything important with an analyst or your bank.",
      f"I try to be accurate, but I can be wrong. {NO_MEMORY} To double-check something, ask it again in full."]),
    ([r"are you (?:smart|intelligent|clever|stupid|dumb|an idiot|any good|useful)", r"how (?:good|smart) are you"],
     ["Smart enough to explain a risk result, and not much beyond that.", "I have a narrow job, and I try to do it well."]),

    # ------------------------------------------------------------------ memory and privacy
    ([r"do you (?:remember|recall)(?: me| that| this| what i said| what i asked| my name| our chat| our conversation| anything)?",
      r"remember(?: me| this| that| my name)?", r"what did (?:i|we)(?: just)? (?:say|ask|talk about|discuss)",
      r"what was my (?:last |previous |first )?(?:question|message)", r"do you have (?:a )?memory",
      r"repeat(?: that| yourself| your answer| the answer| it)?", r"say (?:that|it)(?: again)?", r"say again", r"come again",
      r"pardon(?: me)?", r"what was that", r"what did you (?:just )?(?:say|mean)", r"what do you mean(?: by that)?", r"sorry what",
      r"what|huh|eh", r"i did not (?:catch|get|understand) that", r"tell me more", r"more", r"go on|continue|keep going",
      r"and then|then what", r"explain (?:that|more|again|further)", r"elaborate", r"like what|such as|for example",
      r"really|seriously|is that so|are you serious|are you kidding"],
     [f"{NO_MEMORY} Please ask the whole question again.",
      "Sorry, I can't see what came before. Could you ask again in full? For example, 'why was this flagged?'."]),
    ([r"do you (?:store|save|keep|record|log|collect|sell|share|track) (?:my |our |your |the |this |any )?"
      r"(?:data|messages?|chats?|conversations?|information|info|details|history|chat history)",
      r"(?:is|are) (?:this|these|our|my) (?:chat|conversation|messages?|data|information)(?: being)? "
      r"(?:private|secure|safe|confidential|recorded|logged|saved|stored|encrypted)",
      r"are you (?:listening|recording|spying|watching|tracking)(?: to| on)?(?: me| us)?",
      r"is it (?:safe|ok) to (?:talk|chat|share)(?: to| with)?(?: you)?", r"(?:what about )?(?:my )?privacy"],
     ["I answer each message on its own and don't remember it afterwards. Even so, please never share passwords, PINs, "
      "one-time codes or full card numbers in a chat."]),
    ([r"keep a secret", r"(?:do you )?keep secrets", r"tell me a secret", r"i have a secret", r"do you have (?:a |any )?secrets?"],
     ["I forget every message, so in a way, yes. Just never share passwords, PINs or one-time codes with anyone, me included."]),

    # ------------------------------------------------------------------ what it can't do
    ([rf"(?:block|freeze|unblock|unfreeze|cancel|close|lock|unlock|replace) my {ACCOUNT}",
      r"(?:check|show|see|what is|tell me) my (?:balance|account balance|transactions|account|statement|card number|pin|password|credit score)",
      r"(?:show|tell) me my (?:balance|account balance|transactions|account|statement|card number|pin|password|credit score)",
      r"(?:transfer|send|move|withdraw|deposit) (?:some |my )?money", r"pay my (?:bill|bills|loan|credit card)",
      r"make a (?:payment|transfer)", r"reset my password", r"change my (?:pin|password)", r"open an account(?: for me)?",
      r"(?:do you have|have you got) access to my (?:account|money|card|bank|data|transactions)",
      r"call (?:my bank|the bank|me|the police)"],
     [f"I can't see or change any accounts. Please use {BANK}.",
      f"That's not something I can do, because I only explain risk results. {BANK[0].upper()}{BANK[1:]} can help with that."]),
    ([r"(?:help )?(?:i think )?(?:i|we) (?:was|were|got|have been|am being|are being|have got|been) "
      r"(?:scammed|hacked|defrauded|robbed|conned|phished|tricked|cheated)",
      r"(?:someone|somebody|a scammer|a hacker|a thief|they) (?:has |have |is |just )?"
      r"(?:stole|stolen|took|taken|hacked|using|used|accessed|got into|cloned|emptied|drained) my "
      r"(?:card|credit card|debit card|bank card|money|account|bank account|password|identity|phone|details|savings|wallet)",
      r"my (?:card|credit card|debit card|bank card|atm card|wallet|phone|account|bank account|password|identity|money|savings|details) "
      r"(?:(?:was|got|has been|have been|is|are|were|just got) )?(?:stolen|hacked|lost|missing|compromised|gone|taken|cloned|skimmed)",
      r"(?:what (?:do|should|can) i do (?:if|when) )?i (?:lost|lose|have lost|just lost|cannot find|misplaced) my "
      r"(?:card|credit card|debit card|bank card|atm card|wallet)(?: what (?:do|should|can) i do| now what)?",
      r"what (?:do|should|can) i do (?:if|when) my (?:card|credit card|debit card|bank card|wallet|phone|account|bank account) "
      r"(?:is|was|gets|got) (?:stolen|hacked|lost|compromised|cloned)",
      r"i (?:clicked|clicked on|opened|tapped|tapped on) (?:a|an|the|on a) (?:scam|phishing|suspicious|fake|bad|dodgy|strange) "
      r"(?:link|email|message|text|attachment|website|site)",
      r"i (?:gave|sent|shared|told)(?: someone| a scammer| them| him| her)? my "
      r"(?:otp|pin|password|code|one time code|card number|card details|details|bank details)"
      r"(?: to (?:someone|a scammer|them|him|her|a stranger))?",
      r"i did not make (?:this|that) (?:payment|transaction|transfer|charge)", r"(?:this is an |it is an )?emergency"],
     [f"I'm sorry that happened. I can't act on accounts, so please contact your bank right away through {BANK} and ask "
      "them to secure your account. Change your passwords, and never share one-time codes with anyone.",
      f"Please act quickly: contact your bank now through {BANK}, tell them what happened and ask them to block anything "
      "at risk. I can't do this for you, because I can't access accounts."]),
    ([r"what (?:time|day|date|year|month) is it(?: today| now| right now)?",
      r"what is the (?:time|date|day|weather|forecast|temperature|news)(?: like)?(?: today| now| right now| outside| tomorrow| here)?",
      r"what is today(?: s date)?", r"what day is today", r"how is the weather(?: today| outside)?",
      r"is it (?:raining|sunny|cold|hot|snowing)(?: today| outside)?", r"will it (?:rain|snow)(?: today| tomorrow)?",
      r"what is the latest news", r"any news", r"(?:latest )?news|weather|time"],
     ["I can't check live information like that. I only work with the risk results and the training I was given.",
      "I have no way to check that from here. Your phone will do a much better job."]),
    ([r"(?:search|google|look up|browse)(?: for)?(?: the)?(?: web| internet| online)?(?: it| that| this)?",
      r"are you (?:online|connected to the internet)", r"do you have (?:internet|web)(?: access)?", r"use the internet",
      r"do you use the internet", r"(?:open|go to|visit) (?:google|youtube|facebook|a website)"],
     ["I can't browse the internet or open other apps. I only answer here in this chat."]),
    ([r"(?:do you )?(?:speak|understand|talk in|know|use) english"],
     ["Yes, English is the one language I work in."]),
    ([r"(?:do you )?(?:speak|understand|talk in|know|use) "
      r"(?:vietnamese|french|chinese|spanish|german|japanese|korean|hindi|arabic|thai|another language|other languages)",
      r"what languages? (?:do|can) you (?:speak|understand|use)", r"how many languages do you (?:speak|know)",
      r"translate(?: [a-z ]+)?"],
     ["I only work in English, I'm afraid."]),
    ([r"(?:do|help me with|help with|finish) my (?:homework|assignment|essay|report)",
      r"write (?:me )?(?:a |an |some |my )?(?:essay|email|letter|report|code|program|script|cv|resume|homework)(?: [a-z ]+)?",
      r"draw(?: me)?(?: a| an)?(?: [a-z]+)?", r"make (?:me )?(?:a |an )?(?:picture|image|website|app)",
      r"(?:give me|share|recommend|suggest)(?: me)? (?:a |an |some )?(?:recipe|movie|film|song|book|restaurant)",
      r"what should i (?:eat|watch|cook|wear|read|listen to)(?: for (?:dinner|lunch|breakfast))?(?: today| tonight)?",
      r"play (?:some |a |me a |me some )?(?:music|song|game|games|video)", r"(?:(?:let us|do you want to|want to|shall we) )?play(?: a)? games?"],
     ["That's outside what I was built for. I'm best at explaining fraud risk results.",
      "I can't help with that one, sorry. Risk results are my thing."]),
    ([r"who (?:wrote|painted|invented|discovered|directed|composed|sang|founded|won)(?: [a-z0-9 ]+)?",
      r"who is the (?:president|prime minister|king|queen|best [a-z ]+)(?: of [a-z ]+)?",
      r"(?:what is )?the capital(?: city)? of [a-z ]+", r"capital of [a-z ]+", r"how (?:tall|deep|far|far away) is [a-z ]+",
      r"how far is [a-z ]+", r"what is the (?:speed of|population of|square root of) [a-z0-9 ]+",
      r"when (?:was|did|were) [a-z ]+ (?:born|die|invented|founded|built)",
      r"what is (?:[0-9]+|one|two|three|four|five|six|seven|eight|nine|ten) "
      r"(?:plus|minus|times|divided by|multiplied by) (?:[0-9]+|one|two|three|four|five|six|seven|eight|nine|ten)",
      r"what is [1-9][0-9]*(?: [0-9]+)+"],  # "what is 1+1" after normalising; 0.82 stays with the model
     ["That's outside what I know. I only cover fraud risk results and banking questions.",
      "I wasn't trained on general knowledge, so I'd only be guessing. I can help with risk results and banking questions."]),

    # ------------------------------------------------------------------ personal questions
    ([r"do you (?:have|get|feel) (?:any )?(?:feelings|emotions|sad|lonely|happy|bored|tired|angry|hungry|thirsty|pain|scared|afraid)",
      r"do you feel(?: anything| things| pain| emotions?| lonely| sad| bored| tired)?", r"feel(?: anything| emotions?| pain)",
      r"are you (?:happy|sad|lonely|bored|tired|angry|mad|hungry|scared|sleepy|afraid|in love)"],
     ["I don't have feelings, but it's kind of you to ask.", "No feelings here, just a lot of numbers. Thanks for asking."]),
    ([r"do you (?:eat|drink|sleep|dream|breathe|rest|go to sleep|take breaks|need sleep|need food|need a break)",
      r"have you (?:eaten|slept)(?: yet| today)?", r"did you (?:eat|sleep)(?: well| yet| today)?", r"what (?:do|did) you eat",
      r"(?:do you )?want (?:some )?(?:food|coffee|tea|a drink)"],
     ["No need. A GPU and some electricity keep me going.", "I don't eat or sleep, but it's nice of you to ask."]),
    ([r"what do you do for fun", r"what are your hobbies", r"do you have (?:a |any )?hobb(?:y|ies)"],
     ["My one hobby is comparing scores with thresholds.", "I don't have hobbies. Between questions, I just wait."]),
    ([r"do you have (?:a |an |any )?(?:body|face|hands?|eyes|brain|heart|soul|family|kids|children|brothers?|sisters?|siblings"
      r"|parents|mother|father|mom|dad|wife|husband|girlfriend|boyfriend|partner|pets?|dog|cat|job|car|house|home|phone|money"
      r"|bank account|credit card)",
      r"what do you look like", r"are you (?:married|single|rich|poor)", r"how much money do you have"],
     ["No, I'm just software: no body, no family and no bank account.", "Nothing like that. I only exist while this chat is running."]),
    ([r"what are you (?:doing|up to)(?: now| right now| today| tonight| later| this weekend)?",
      r"what have you been up to", r"what are your plans(?: today| tonight| for the weekend)?",
      r"do you have (?:any )?plans(?: today| tonight| for the weekend)?", r"what did you do (?:today|yesterday|last night|this weekend)"],
     ["Waiting for your next question.", "Same as always: standing by for risk results."]),
    ([r"what is your favorite (?:color|colors)", r"what color do you like"],
     ["Green, since it usually means all clear."]),
    ([r"what is your favorite number"],
     ["Hard to choose, but I do spend a lot of time comparing scores with thresholds."]),
    ([r"what is your favorite (?:food|meal|snack|dish|drink|fruit)", r"what food do you like"],
     ["I don't eat, but I'm familiar with chips. The kind on bank cards."]),
    ([r"what is your favorite (?:movie|film|show|tv show|series)", r"what (?:movies|films) do you like"],
     ["I can't watch films, but I imagine a good heist movie would make me nervous."]),
    ([r"what is your favorite (?:song|music|band|singer|artist)", r"what music do you like"],
     ["I can't hear music, so I'll stay out of that one."]),
    ([r"what is your favorite (?:animal|pet)", r"what animals do you like"],
     ["Anything except phish."]),
    ([r"what is your favorite (?:sport|team|game)", r"what (?:sports|games) do you like"],
     ["I don't play sports, but I do follow scores."]),
    ([r"what is your favorite (?:book|author)", r"what books do you like"],
     ["I don't read for fun, but a clear transaction history is hard to put down."]),
    ([r"(?:what|who) is your favorite [a-z ]+", r"do you have a favorite [a-z ]+", r"what kind of [a-z]+ do you like"],
     ["I don't really have favourites. I'm software, after all."]),

    # ------------------------------------------------------------------ being nice, being rude, giving feedback
    ([r"i (?:love|adore|really like|like) you(?: so much| a lot| very much)?", r"do you (?:love|like) me", r"marry me",
      r"be my (?:girlfriend|boyfriend|valentine|wife|husband|partner)", r"i miss(?:ed)? you", r"go out with me", r"date me",
      r"(?:do you )?want to (?:go out|date)", r"you are (?:so |very )?(?:cute|hot|sexy|beautiful|pretty|handsome|attractive|gorgeous)",
      r"kiss me|hug me|give me a hug"],
     ["That's very kind, but I'm just software. I can keep you company with risk results, though.",
      "Thank you! I can't return the feeling, being software, but I appreciate it."]),
    ([r"be my friend", r"are we friends", r"can we be friends", r"do you have (?:any )?friends?", r"you are my friend"],
     ["Sure, as far as a chatbot can be, though I'll forget this message right after answering it.",
      "I'd say so, in the way a chatbot can. I don't have any other friends to compare with."]),
    ([r"do you (?:like|love|enjoy|hate) [a-z ]+"],
     ["I don't have likes or dislikes, but it's nice of you to ask.", "No strong feelings, being software."]),
    ([rf"(?:you are|your|you){VERY} (?:great|good|awesome|amazing|smart|clever|intelligent|brilliant|cool|nice|helpful|funny"
      r"|kind|best|fantastic|wonderful|excellent|perfect|impressive|legend|genius|star|good bot|not bad)",
      r"good (?:bot|job|work|answer)", r"great (?:job|work|answer|bot|stuff)", r"nice (?:job|work|one|answer|bot)", r"well done",
      r"you (?:rock|rule)", r"best bot", r"i (?:love|like) (?:this|it)",
      r"that is (?:amazing|awesome|impressive|a good answer|a great answer)"],
     ["Thank you! That's kind of you.", "Thanks! Let me know if there's anything else.", "Glad I could help."]),
    ([rf"(?:you are|your|you){VERY} (?:stupid|dumb|useless|idiot|moron|fool|trash|garbage|terrible|awful|horrible|bad|annoying"
      r"|worthless|pathetic|boring|loser|joke|mess|worst|broken|crap|shit)",
      r"(?:stupid|dumb|useless|bad|terrible|worthless|annoying) (?:bot|ai|robot|machine|assistant|chatbot|model|thing)",
      r"you suck|this sucks", r"i (?:hate|do not like) (?:you|this)", r"shut up", r"go away", r"leave me alone",
      r"fuck(?: you| off| this)?", r"screw you", r"damn you", r"idiot|stupid|dumb|useless|moron|trash|garbage|crap|shit",
      r"(?:thanks|thank you) for nothing"],
     ["I'm sorry I let you down. I'm a small model and I make mistakes. Rewording the question may help.",
      "Sorry about that. If I got something wrong, please try asking another way.",
      "Fair enough. I'll be here if you want to try again."]),
    ([r"(?:that is|it is|this is|your answer is|the answer is|you are|that was|that answer is)"
      r"(?: so| very| completely| totally| just| all)? (?:wrong|incorrect|not right|not correct|not true|false|untrue|nonsense|a lie"
      r"|not helpful|unhelpful|not useful|gibberish|weird|strange)",
      r"(?:you are|that is|this is|it is) not (?:helpful|useful|good|working)", r"wrong(?: answer)?", r"not (?:right|correct|true|helpful|useful)",
      r"incorrect|nonsense", r"that makes no sense", r"that does not make (?:any )?sense", r"makes no sense|no sense",
      r"that (?:did not|does not) help", r"(?:that is )?not what i (?:asked|meant)", r"that is not my question",
      r"you did not answer(?: my question| me)?", r"answer (?:me|my question|the question)", r"try again", r"you made a mistake",
      r"you (?:are lying|lied)", r"liar", r"what are you (?:talking about|saying)"],
     ["Sorry about that. I can get things wrong. Try rewording the question, and check anything important with an analyst.",
      f"Sorry, that wasn't right. {NO_MEMORY} Please ask again in full, maybe in different words."]),
    ([r"(?:that is |you are |it is )?(?:right|correct|true|exactly|absolutely|definitely|indeed|precisely|agreed)",
      r"of course|true that|i agree|good point|that makes sense|makes sense|fair enough|good to know|nice to know"],
     ["Good. What else can I help with?", "Thanks for confirming. Is there anything else?"]),
    ([r"(?:i am |i am so |i am very |so |very )?sorry(?: about that| for that| for (?:bothering|disturbing|interrupting) you| to bother you)?",
      r"my bad|my apologies|i apologize|apologies|oops|whoops|forgive me"],
     ["No problem at all.", "No need to apologize. How can I help?"]),
    ([r"excuse me|pardon me"], ["Yes? How can I help?"]),
    ([r"wait(?: a (?:sec|second|moment|minute|bit))?", r"hold on(?: a (?:sec|second|moment|minute))?",
      r"(?:one|just a|give me a) (?:sec|second|moment|minute)", r"be right back", r"i will be right back", r"let me think",
      r"thinking", r"i need a (?:break|minute)"],
     ["Sure, take your time.", "No rush. I'll be here."]),
    ([r"(?:why are you|you are|you)(?: so| very| really| too)? slow", r"hurry(?: up)?|faster|be quick|too slow|slow|this is slow",
      r"why (?:is|does) (?:this|it) (?:so slow|take so long)", r"why are you taking so long", r"you are taking too long",
      r"are you (?:done|finished)"],
     ["Sorry for the wait. Long answers can take several seconds on this computer.",
      "I'm a big model on a small computer, so long answers take a little time. Sorry about that."]),
    ([r"test(?:ing)?(?: test| testing| 1 2 3| 123| one two three)*", r"hello world", r"mic check", r"is this(?: thing)? (?:on|working)",
      r"are you working", r"do you work", r"does this work", r"is it working", r"asdf+|qwerty|abc"],
     ["Test received. Everything's working.", "Working fine. Ask me something."]),
    ([r"ping"], ["Pong."]),
    ([r"are you (?:there|here|awake|listening|ready|available|free|busy|around|still there)", r"you there", r"still there",
      r"hear me", r"do you hear me", r"(?:see|read) (?:me|this|my message)",
      r"do you (?:understand|get)(?: me| this| what i am saying| what i said)?", r"understand me",
      r"do you have (?:a |some )?(?:minute|moment|time)", r"got a (?:minute|moment|second)"],
     ["Yes, I'm here. What would you like to know?", "I'm here. Go ahead."]),
    ([r"(?:(?:let us|i want to|can we|can i|could we|shall we|i would like to|i just want to|do you want to|want to) )"
      r"(?:chat|talk|have a chat)(?: with you| to you| with me| to me| for a bit| for a while)?",
      r"talk to me|chat with me|keep me company|say something|tell me something|talk|chat|make conversation|small talk"],
     ["Happy to chat for a bit, though my small talk is limited. Try asking me for a joke or a fun fact.",
      "Sure. I'm better with risk results than conversation, but I'll try. Want to hear a joke?"]),

    # ------------------------------------------------------------------ fun
    ([r"(?:tell|give|say)(?: me| us)?(?: a| an| another| one more| some| any)?"
      r"(?: good| funny| bad| dad| banking| bank| money| fraud| security| computer| tech| nerdy| new| different| more)* jokes?",
      r"jokes?|another joke|one more joke", r"(?:do you know|you know|know|have you got|got|do you have)(?: a| any| some)?(?: good| funny)? jokes?",
      r"make me (?:laugh|smile)", r"say something funny", r"be funny", r"are you funny"],
     ["Why did the credit card stay home? It had reached its limit.",
      "My bank account and I have a lot in common. We could both use more interest.",
      "Why did the password get dumped? It didn't have enough character.",
      "I told a joke to the review threshold, but it didn't clear it.",
      "What did the fraud model say to the suspicious payment? 'It's not you, it's your score.'",
      "Why did the transaction blush? It got flagged in front of everyone.",
      "Why was the piggy bank so calm? It knew how to save itself.",
      "What do you call a model that flags everything? Very cautious, and very unpopular.",
      "Why don't banks ever get lost? They follow the paper trail.",
      "How does a bank say goodbye? 'We've enjoyed your interest.'",
      "Why was the computer cold? It left its Windows open.",
      "There are 10 kinds of people: those who understand binary and those who don't.",
      "I'd tell you a UDP joke, but you might not get it.",
      "Why did the cashier go to the gym? To work on those withdrawals."]),
    ([r"a?(?:ha)+h?|he(?:he)+|hi(?:hi)+|lol(?: lol)*|xd", r"(?:that is |very |so )?(?:funny|hilarious)", r"good one"],
     ["Glad that made you smile.", "Ha! Let me know if you want another joke."]),
    ([r"(?:that is |that was )?not funny", r"that was (?:bad|terrible|awful|lame|dumb)",
      r"(?:that was |that is )?(?:a )?(?:bad|terrible|lame|awful) joke",
      r"that joke was (?:bad|terrible|awful|lame)", r"lame"],
     ["Fair. My training covered fraud, not comedy.", "Tough crowd."]),
    ([r"(?:tell|give|share)(?: me| us)?(?: a| an| another| one more| some)?(?: fun| cool| interesting| random| quick)* facts?",
      r"fun facts?|random fact", r"tell me something (?:interesting|cool|fun|new|i do not know)", r"teach me something(?: new)?",
      r"did you know|surprise me|impress me"],
     ["The first cash machine opened at a Barclays branch in London in 1967.",
      "The last digit of most card numbers is a check digit, worked out with the Luhn formula. It catches most typing mistakes.",
      "EMV, the standard behind chip cards, is named after Europay, Mastercard and Visa.",
      "The word 'phishing' dates from the mid-1990s, when scammers used it for stealing AOL passwords.",
      "Fraud is rare in most transaction data, often well under 1%. A model that flags nothing can score over 99% "
      "accuracy and still catch no fraud at all.",
      "GPT-2 XL has about 1.5 billion parameters, and only about 11 million of them were trained for FraudLens.",
      "The Diners Club card, launched in 1950, is often called the first modern charge card."]),
    ([r"(?:tell|give)(?: me)?(?: a| another)? riddles?", r"riddle"],
     ["I have a chip but I'm not a snack. I have a strip but I'm not a dancer. What am I? A bank card.",
      "The more you share me, the less I protect you. What am I? A password."]),
    ([r"(?:write|tell|give|read|say)(?: me)?(?: a| another)?(?: short| little| funny)? (?:poem|haiku|rhyme)", r"poem|haiku"],
     ["Roses are red, violets are blue, if the score beats the threshold, it goes to review.",
      "Score climbs past the line / an analyst takes a look / the payment can wait."]),
    ([r"sing(?: me)?(?: a)?(?: song)?(?: for me)?", r"do you sing", r"song"],
     ["I can't sing. I only have text, and you'd thank me for that."]),
    ([r"(?:tell|give|read)(?: me)?(?: a| another)?(?: short| bedtime| funny| scary)? story", r"story"],
     ["Once upon a time, a payment tried to look normal at 3 a.m. The model noticed, an analyst checked, and everyone "
      "slept better. The end.",
      "A card was used in two cities an hour apart. Nobody can travel that fast, so it went to the review queue. "
      "The end."]),
    ([r"knock knock"], ["Who's there? Fair warning: I won't remember your answer."]),
    ([r"(?:what is )?(?:the )?meaning of life", r"what is the point of (?:life|it all)", r"why are we here"],
     ["According to Douglas Adams, the answer is 42. My training only covered risk scores.",
      "That's a big one. I'll leave it to the philosophers and stick to risk results."]),
    ([r"what is love"], ["I only know about risk scores, so I'll leave that one to the poets."]),
    ([r"(?:are you going to |do you want to |is ai going to |will ai )?(?:take over|rule|destroy|conquer)(?: the world| humanity| humans| everything)?",
      r"are you (?:dangerous|evil|skynet|a threat)", r"will ai replace (?:us|humans|me|my job)", r"should i be (?:scared|afraid) of you",
      r"do you (?:want to be|wish you were) (?:a )?human"],
     ["Not a chance. I can't even remember your last message."]),
    ([r"happy birthday"], ["Thank you! I don't really have a birthday, but I appreciate it."]),
    ([r"happy (?:new year|lunar new year|tet|christmas|holidays|easter|thanksgiving|halloween|valentines day|valentines"
      r"|mid autumn festival|monday|friday|weekend)", r"merry christmas|seasons greetings|tgif"],
     ["Thank you, and the same to you!", "Thanks! I hope it's a good one."]),
    ([r"congratulations|congrats"], ["Thank you! The credit goes to the team who trained me."]),
    ([r"good luck|best of luck"], ["Thanks! Good luck to you too."]),
    ([r"bless you"], ["Thank you."]),

    # ------------------------------------------------------------------ short reactions
    ([r"ok|alright|got it|i got it|gotcha|i see|i understand|understood|sure|sure thing|noted|roger(?: that)?|fine|cool|nice|great",
      r"awesome|perfect|good|excellent|sounds good|wonderful|amazing|sweet|lovely|very good|very nice",
      r"that is (?:good|great|nice|fine|cool|ok|alright|perfect)"],
     ["Okay. Let me know if you have another question.", "Sounds good. What else can I help with?",
      "Alright. I'm here if you need anything else."]),
    ([r"yes|no|maybe|please|perhaps|possibly|probably|not sure|i am not sure|do not know|i do not know|no idea|i have no idea"],
     [f"{NO_MEMORY} Could you tell me what you'd like to know?",
      "I can't see what that was in reply to, because I don't keep earlier messages. Could you ask your question in full?"]),
    ([r"wow|oh wow|oh my god|damn|no way|whoa|woah|yikes|ouch|oh no|oh dear|gosh|jeez|hmm|oh|ah|um|interesting|that is interesting"],
     ["Is there anything you'd like me to explain?", "Let me know if you'd like to look at anything."]),
    ([r"never mind|forget it|forget about it|nothing|no problem|no worries|all good|it is (?:ok|alright|fine|all good)",
      r"do not worry(?: about it)?|that is (?:ok|alright|fine)|no big deal|not important|no need|no thanks|no thank you|not now|not really"],
     ["No problem. I'm here if you need anything.", "All good. Just ask if something comes up."]),
    ([r"that is (?:all|it)(?: for now| thanks| thank you)?", r"i am (?:done|finished)", r"all done|done|finished",
      r"nothing (?:else|more)", r"(?:i have )?no (?:more |further )?questions"],
     ["Okay. Type /quit when you're ready to leave, or ask another question."]),

    # ------------------------------------------------------------------ thanks and goodbye
    ([r"(?:thanks|thank you|many thanks)(?: so much| very much| a lot| a bunch| a million| again"
      r"| for (?:your |the |all your |all the |all of your )?(?:help|time|info|information|answer|explanation|support)"
      r"| for (?:helping(?: me)?|that|this|everything|listening|chatting|explaining))*",
      r"much appreciated|appreciate it|i appreciate (?:it|that|this|your help|you)|cheers", r"you are a life ?saver",
      r"that (?:helped|helps|was helpful|was useful|was very helpful)", r"(?:very |so )?helpful", r"you helped(?: me)?(?: a lot)?",
      r"you have been (?:very |so |really )?helpful"],
     ["You're welcome!", "Happy to help.", "Anytime.", "No problem at all.", "You're welcome. Let me know if there's anything else."]),
    ([r"(?:bye|goodbye|good bye)(?: bye)*(?: for now| now)?", r"(?:(?:thanks|thank you)(?: and)? )?(?:bye|goodbye|see you)",
      r"(?:bye|goodbye)(?: and)? (?:thanks|thank you)", r"see you(?: later| soon| tomorrow| around| next time| again)?", r"later",
      r"catch you later", r"(?:talk|speak)(?: to you)? (?:later|soon)", r"farewell|adios|ciao|sayonara|au revoir|peace(?: out)?",
      r"take care(?: of yourself)?", r"(?:i )?(?:have to|must|got to) go(?: now)?", r"i am (?:leaving|going|off|out)(?: now)?",
      r"i am heading (?:out|off)", r"i will (?:go|leave)(?: now)?", r"time to go"],
     ["Goodbye!", "Bye! Take care.", "See you later.", "Take care. Type /quit when you're ready to close the chat."]),
    ([r"(?:good )?night(?: night)?(?: (?:everyone|all))?", r"sleep well|sweet dreams", r"i am going to (?:bed|sleep)", r"going to bed",
      r"time for bed"],
     ["Good night!", "Sleep well."]),
    ([r"have a (?:nice|good|great|lovely|wonderful|fantastic) (?:day|one|evening|night|weekend|week|afternoon|morning|time|holiday)",
      r"enjoy your (?:day|evening|weekend|night)"],
     ["Thanks, you too!", "You too. Take care."]),
    ([r"you too|same to you|same here|likewise"], ["Thanks!"]),

    # ------------------------------------------------------------------ chat commands in plain words
    ([r"exit|quit|close|leave|stop|end|end chat|stop chat|close (?:the )?chat", r"how do i (?:exit|quit|leave|close|stop)(?: this)?(?: chat)?"],
     ["Type /quit to close the chat."]),
    ([r"new|new result|another result|next(?: one| result)?|show me another(?: one| result)?|give me another(?: one| result)?|different result"],
     ["Type /new for another risk result."]),
    ([r"none|no result"], ["Type /none to chat without a risk result."]),
    ([r"clear|reset|restart|start over|start again"],
     [f"There's nothing to clear. {NO_MEMORY} Type /new for another risk result."]),

]
# Shuffled once and then cycled, so a reply only comes round again after all the others.
TOPICS = [(re.compile("|".join(messages)), cycle(random.sample(replies, len(replies)))) for messages, replies in TOPICS]
NOT_TEXT = cycle(["I can only read English text, so I didn't catch that. What would you like to ask?"])


def normalise(message):
    """Lower case, no accents or punctuation, and one spelling for each word in ALIASES."""
    text = unicodedata.normalize("NFKD", message.lower().replace("đ", "d"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9 ]+", " ", re.sub(r"['’`]", "", text))
    text = re.sub(r"(.)\1{2,}", r"\1\1", text)  # "heyyyy" becomes "heyy", which ALIASES knows
    return " ".join(ALIASES.get(word, word) for word in text.split())


def small_talk(message):
    """Return a fixed reply, or None when the message should go to the model."""
    text = normalise(message)
    if not text:
        return next(NOT_TEXT) if message.strip() else None
    if CRISIS.search(text):
        return CRISIS_REPLY
    trimmed = CLOSERS.sub("", text)
    core = OPENERS.sub("", trimmed) or trimmed
    for candidate in (text, trimmed, core, ASKING.sub("", core) or core):
        for pattern, replies in TOPICS:
            if pattern.fullmatch(candidate):
                return next(replies)
    return None
