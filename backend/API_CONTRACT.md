# API Contract – System

## Cycles
GET /cycles/my-cycles/
Returns user cycle history.

## Predictions
GET /predictions/summary/
Returns:
- mean_cycle_length
- variability
- variability_type
- daily_suggestions

## Reminders
GET /reminders/status/
Returns reminder message if period is near.

## Chatbot
GET /chatbot/chat/?message=<text>
Returns chatbot reply (general + personal).
