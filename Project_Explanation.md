# FitPlan AI — Complete Project Explanation

## 1. Project Overview
**FitPlan AI** ek AI-powered desktop fitness aur nutrition application hai jo user ke profile, goals, aur preferences ke mutabiq 7-day diet plan, 7-day workout plan, grocery summary, aur multilingual AI Coach chatbot provide karti hai. Iska visual theme **burgundy aur gold** hai, aur isay desktop shortcut + custom diet/dumbbell icon ke zariye bina terminal window ke silently launch kiya ja sakta hai.

## 2. Tech Stack & Tools Used
- **Python:** Core application aur module logic ke liye.
- **Tkinter (`tkinter`):** Desktop GUI (login screen, assessment forms, plan views, aur AI Coach chat window) ke liye.
- **Pandas (`pandas`):** CSV datasets (`foods.csv`, `exercises.csv`) ko read, filter, aur process karne ke liye.
- **OpenRouter API (`openrouter/free` + fallback models):** AI Coach chatbot ke live replies ke liye (Urdu script, Roman Urdu, aur English mein).
- **Threading (`threading`):** API requests ko background mein chalane ke liye taake UI freeze na ho aur button states (`Sending...` -> normal) smooth rahein.
- **VBScript (`launch_fitplan.vbs`) + `.ico` Icon:** `.venv\Scripts\pythonw.exe` ke zariye direct, silent desktop launch aur custom diet + dumbbell icon ke liye.
- **Virtual Environment (`.venv`) & Git/GitHub:** Isolated dependencies aur team collaboration ke liye.

## 3. End-to-End Flow (Perceive -> Decide -> Act)
1. **Desktop Entry & Login:** User desktop par `FitPlan AI` shortcut double-click karta hai; silent launcher `login_tkinter.py` open karta hai.
2. **Perceive:** User age, height, weight, goal, dietary preference, aur equipment (`Bodyweight Only`, `Home Dumbbells`, `Full Gym`, waghera) enter aur validate karta hai.
3. **Decide:** System `foods.csv` aur `exercises.csv` ke sath matching kar ke daily calories/macros, meal plan, workout plan, aur safe edge-case handling (jaise weight `< 45 kg` par supportive/encouraging message) tayyar karta hai.
4. **Act:** Burgundy aur gold UI mein 7-day meal plan (light fast-food cheat-day options ke sath), 7-day workout plan, grocery summary, aur **FitPlan AI Coach** chat window display hoti hai.

## 4. Files & Folders Purpose
| File / Folder | Purpose |
| :--- | :--- |
| `login_tkinter.py` | Application ka entry point; login screen dikhata hai aur authenticate hone ke baad main UI open karta hai. |
| `ui_tkinter.py` | Main GUI/UI layer; assessment screens, 7-day diet aur workout views, grocery list, burgundy/gold styling, aur AI Coach chat window handle karta hai. |
| `perceive.py` | **Perceive module:** User inputs ko read, normalize, aur validate karta hai. |
| `decide.py` | **Decide module:** Profile, goal, equipment, aur safety rules ki buniyad par best meal/workout plan aur edge-case decisions select karta hai. |
| `act.py` | **Act module:** Selected plan, macros, grocery summary, aur exercises ko UI-ready format mein present karta hai. |
| `modules/chatbot.py` | **AI Coach backend (`FitPlanChatbot`):** OpenRouter API integration, multi-model fallback, instant greetings, aur language/script matching handle karta hai. |
| `foods.csv` | Nutrition dataset jismein foods, calories, macros, aur meal categories maujood hain. |
| `exercises.csv` | Workout dataset jismein exercises, target muscle groups, aur equipment requirements maujood hain. |
| `.env` | Secret `OPENROUTER_API_KEY` store karne ke liye (security ke liye GitHub par push nahi kiya jata). |
| `launch_fitplan.vbs` | Silent desktop launcher jo bina black command window ke app start karta hai. |
| `fitplan_coach_icon.ico` | Desktop shortcut ka custom diet + dumbbell icon. |

## 5. UI-Focused 3-Member PPT Division (12 Slides)
- **Zainab-Iman (Slides 1–4 — Desktop Entry, Theme & Chat UI):** Title/overview, burgundy & gold visual theme, desktop shortcut/icon experience, aur AI Coach chat window UI.
- **Hajra-Asif (Slides 5–8 — Login, Profile & Diet Views):** Login screen, profile/assessment forms, 7-day meal plan UI (with light cheat-day options), aur grocery list + supportive low-weight UI message.
- **Abdul-Rehman (Slides 9–12 — Workout UI, Flow & Live Demo):** 7-day workout plan UI, navigation/button states (`Sending...` to normal), live UI walkthrough, aur UI summary/wrap-up.

## 6. Viva / Q&A Quick Notes
- **Perceive:** Data capture aur validation.
- **Decide:** Plan selection aur safety edge cases.
- **Act:** Visual rendering aur user interaction.
- **Chatbot:** Multilingual real-time fitness guidance with background threading.