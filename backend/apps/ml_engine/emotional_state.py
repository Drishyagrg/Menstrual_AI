"""
Emotional State Classification — Pure Rule-Based.

NO TRAINING, NO SAVED MODELS, NO PRETRAINED DATA.
Uses cycle phase + selected emotions to classify.
This matches our "small data learning" thesis:
  - ML is reserved for cycle prediction (where we train on each user's OWN data)
  - Emotions use transparent rules (works immediately for every user, zero cold-start)
"""


class EmotionalStateClassifier:
    """
    Rule-based classifier that works IMMEDIATELY with zero training data.
    Cycle phase + selected emotions → classification with suggestion.
    """

    # Cycle phases (based on cycle day)
    PHASES = {
        "menstrual": (1, 5),       # Days 1-5
        "follicular": (6, 13),     # Days 6-13
        "ovulation": (14, 16),     # Days 14-16
        "luteal": (17, 35),        # Days 17-35
    }

    # Emotion categories that users select from
    EMOTION_MAPPING = {
        # Positive emotions
        "happy": "positive",
        "calm": "positive",
        "energetic": "positive",
        "peaceful": "positive",
        "content": "positive",
        # Anxious emotions
        "anxious": "anxious",
        "stressed": "anxious",
        "worried": "anxious",
        "nervous": "anxious",
        "panicked": "anxious",
        # Irritable emotions
        "irritable": "irritable",
        "angry": "irritable",
        "frustrated": "irritable",
        "annoyed": "irritable",
        "cranky": "irritable",
        # Sad emotions
        "sad": "sad",
        "down": "sad",
        "emotional": "sad",
        "blue": "sad",
        # Tired emotions
        "tired": "tired",
        "exhausted": "tired",
        "drained": "tired",
        "sleepy": "tired",
        "fatigued": "tired",
    }

    @classmethod
    def get_phase(cls, cycle_day):
        """Determine cycle phase from day number."""
        if cycle_day <= 5:
            return "menstrual"
        elif cycle_day <= 13:
            return "follicular"
        elif cycle_day <= 16:
            return "ovulation"
        else:
            return "luteal"

    @classmethod
    def classify(cls, cycle_day, selected_emotions, custom_note=""):
        """
        Classify emotional state using pure rules.

        Args:
            cycle_day: int (1-35)
            selected_emotions: list of strings (from EMOTION_MAPPING keys)
            custom_note: optional text (stored but not used in classification)

        Returns:
            dict with state, subtype, confidence, reason, suggestion
        """
        phase = cls.get_phase(cycle_day)

        # Count emotion categories
        counts = {
            "positive": 0, "anxious": 0, "irritable": 0,
            "sad": 0, "tired": 0, "other": 0,
        }
        for emotion in selected_emotions:
            category = cls.EMOTION_MAPPING.get(emotion.lower(), "other")
            counts[category] += 1

        # ========== RULE SET ==========

        # RULE 1: Anxious detection
        if counts["anxious"] > 0:
            if phase == "luteal":
                return {
                    "state": "anxious",
                    "subtype": "PMS-related anxiety",
                    "confidence": "high",
                    "reason": f"Anxiety detected during {phase} phase (common)",
                    "suggestion": "Try deep breathing, herbal tea, or gentle exercise",
                }
            return {
                "state": "anxious",
                "subtype": "general anxiety",
                "confidence": "medium",
                "reason": "Anxiety detected",
                "suggestion": "Consider mindfulness or talking to someone",
            }

        # RULE 2: Irritable detection
        if counts["irritable"] > 0:
            if phase in ["luteal", "menstrual"]:
                return {
                    "state": "irritable",
                    "subtype": "hormonal irritability",
                    "confidence": "high",
                    "reason": f"Irritability common during {phase} phase",
                    "suggestion": "Take breaks when needed, be gentle with yourself",
                }
            return {
                "state": "irritable",
                "subtype": "general irritability",
                "confidence": "medium",
                "reason": "Irritability detected",
                "suggestion": "Step away and take a few deep breaths",
            }

        # RULE 3: Sad detection
        if counts["sad"] > 0:
            return {
                "state": "sad",
                "subtype": "emotional low",
                "confidence": "medium",
                "reason": "Sadness detected",
                "suggestion": "It's okay to feel this way. Be kind to yourself.",
            }

        # RULE 4: Tired detection
        if counts["tired"] > 0:
            if phase == "menstrual":
                return {
                    "state": "tired",
                    "subtype": "period fatigue",
                    "confidence": "high",
                    "reason": "Fatigue common during period",
                    "suggestion": "Rest is important! Listen to your body.",
                }
            return {
                "state": "tired",
                "subtype": "low energy",
                "confidence": "medium",
                "reason": "Low energy detected",
                "suggestion": "Ensure adequate sleep and iron-rich foods",
            }

        # RULE 5: Positive emotions (2+)
        if counts["positive"] >= 2:
            return {
                "state": "positive",
                "subtype": "good mood",
                "confidence": "high",
                "reason": "Multiple positive emotions detected",
                "suggestion": "Great mood! Perfect time for activities you enjoy!",
            }

        # RULE 6: Phase-based defaults
        phase_defaults = {
            "menstrual": {
                "state": "neutral",
                "suggestion": "Take it easy during your period. Rest if needed.",
            },
            "follicular": {
                "state": "energetic",
                "suggestion": "Good time for exercise and starting new projects!",
            },
            "ovulation": {
                "state": "confident",
                "suggestion": "Great time for socializing and communication!",
            },
            "luteal": {
                "state": "focused",
                "suggestion": "Good time for organizing and planning.",
            },
        }

        default = phase_defaults.get(phase, phase_defaults["follicular"])
        return {
            "state": default["state"],
            "subtype": f"typical {phase} phase",
            "confidence": "low",
            "reason": f"Typical {phase} phase pattern",
            "suggestion": default["suggestion"],
        }

    @classmethod
    def get_insights(cls, user_logs):
        """
        Generate insights from user's emotional history.
        Still rule-based — no ML!
        """
        if len(user_logs) < 5:
            return ["Log more emotions to see patterns!"]

        # Count emotions by phase
        phase_counts = {
            "menstrual": {"logs": [], "anxious": 0, "irritable": 0},
            "follicular": {"logs": [], "anxious": 0, "irritable": 0},
            "ovulation": {"logs": [], "anxious": 0, "irritable": 0},
            "luteal": {"logs": [], "anxious": 0, "irritable": 0},
        }

        for log in user_logs:
            phase = cls.get_phase(log["cycle_day"])
            phase_counts[phase]["logs"].append(log)
            if log.get("classified_state") == "anxious":
                phase_counts[phase]["anxious"] += 1
            if log.get("classified_state") == "irritable":
                phase_counts[phase]["irritable"] += 1

        # Generate insights
        insights = []
        for phase, data in phase_counts.items():
            total = len(data["logs"])
            if total >= 3:
                anxious_pct = (data["anxious"] / total) * 100
                irritable_pct = (data["irritable"] / total) * 100

                if anxious_pct > 50:
                    insights.append(f"You often feel anxious during {phase} phase")
                if irritable_pct > 50:
                    insights.append(f"You often feel irritable during {phase} phase")

        return insights if insights else [
            "Your emotions are well-balanced across your cycle!"
        ]
