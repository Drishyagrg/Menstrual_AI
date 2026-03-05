"""
Chatbot Knowledge Base — Upgraded with TF-IDF + Cosine Similarity.
Each entry has multiple 'queries' (different phrasings) mapped to one answer.
The NLP engine vectorizes all queries and finds the closest match.
"""

FAQ_KNOWLEDGE = {
    "normal cycle": (
        "A normal menstrual cycle usually ranges between 21 to 35 days. "
        "The average is around 28 days, but individual variation is completely normal."
    ),
    "mood swings": (
        "Hormonal changes during the menstrual cycle — especially drops in estrogen and progesterone — "
        "can affect mood, energy, and emotional sensitivity."
    ),
    "irregular cycle": (
        "Stress, hormonal imbalance, lifestyle changes, illness, or significant weight changes "
        "can cause irregular cycles. Consistent tracking helps identify patterns over time."
    ),
    "cramps": (
        "Cramps (dysmenorrhea) are common during periods due to uterine muscle contractions. "
        "A warm compress, hydration, and light stretching can help. Severe cramps should be evaluated by a doctor."
    ),
    "pms": (
        "Premenstrual Syndrome (PMS) includes symptoms like bloating, mood changes, fatigue, and headaches "
        "that occur in the days before your period. These are caused by hormonal fluctuations."
    ),
    "ovulation": (
        "Ovulation typically occurs around 14 days before your next period. "
        "Signs include a slight rise in basal body temperature and changes in cervical mucus."
    ),
    "late period": (
        "A period can be late due to stress, illness, weight changes, travel, or hormonal factors. "
        "If it's consistently late, consult a healthcare professional."
    ),
    "what is ewma": (
        "EWMA stands for Exponentially Weighted Moving Average. "
        "This system uses it to smooth out irregularities in your cycle history "
        "and give more stable, reliable predictions by weighing recent cycles more heavily."
    ),
    "how prediction works": (
        "This system uses an ensemble of Ridge Regression, Random Forest, and SVR "
        "combined with EWMA smoothing to predict your next cycle. "
        "It learns from your personal cycle history rather than population averages, "
        "making predictions more personalized over time."
    ),
    "variability": (
        "Cycle variability refers to how much your cycle length changes from month to month. "
        "A standard deviation below 2 days is considered regular; above 5 days is irregular."
    ),
    "confidence interval": (
        "The confidence interval shows the range within which your actual cycle length "
        "is likely to fall (95% probability). A narrower range means more reliable predictions."
    ),
    "fatigue": (
        "Fatigue is common before and during your period due to hormonal changes and blood loss. "
        "Prioritize sleep, balanced meals with iron-rich foods, and light activity."
    ),
    "headache": (
        "Hormonal headaches often occur before or during menstruation. "
        "Staying hydrated, getting regular sleep, and reducing stress can help prevent them."
    ),
}


# ---------- TF-IDF Intent Corpus ----------
# Maps multiple phrasings → intent key for cosine similarity matching
INTENT_CORPUS = {
    "next_period": [
        "when is my next period",
        "next cycle date",
        "when will i get my period",
        "predict my period",
        "period date prediction",
        "when does my next cycle start",
        "expected period date",
        "how many days until my period",
    ],
    "regularity": [
        "is my cycle regular",
        "am i regular",
        "is my period irregular",
        "cycle regularity check",
        "how regular is my cycle",
        "do i have a regular period",
        "irregular cycle check",
    ],
    "confidence": [
        "how accurate is the prediction",
        "prediction confidence",
        "how sure are you",
        "uncertainty range",
        "confidence interval",
        "how reliable is this",
        "prediction accuracy",
        "confidence range",
        "confidence range?",
        "range of prediction",
        "prediction range",
        "how certain is the date",
        "accuracy of prediction",
        "how confident are you",
    ],
    "average_cycle": [
        "average cycle length",
        "mean cycle length",
        "how long is my cycle",
        "typical cycle duration",
        "what is my cycle length",
        "cycle length average",
    ],
    "mood_suggestions": [
        "how do i feel today",
        "mood suggestions",
        "give me advice",
        "help me feel better",
        "any tips for me",
        "what should i do today",
        "lifestyle suggestions",
        "health tips",
    ],
    "variability": [
        "cycle variability",
        "standard deviation of my cycle",
        "how variable is my cycle",
        "cycle consistency",
        "how much does my cycle change",
    ],
    "emotional_state": [
        "what is my emotional state",
        "classify my mood",
        "emotional classification",
        "am i stressed",
        "how am i feeling emotionally",
        "emotional health check",
    ],
    "greeting": [
        "hi",
        "hello",
        "hey",
        "whats up",
        "good morning",
        "good evening",
        "howdy",
        "hi there",
        "hey there",
    ],
    "pms_check": [
        "do i have pms",
        "am i in pms",
        "is this pms",
        "why am i emotional before period",
        "pms symptoms",
        "am i getting pms",
        "premenstrual syndrome",
        "pms check",
    ],
    "thanks": [
        "thank you",
        "thanks",
        "ok thanks",
        "thanks a lot",
        "thank you so much",
        "thx",
        "ty",
        "appreciated",
    ],
}