# 👋 Hey everyone! Welcome to FairLens

So, what exactly is this? 

Basically, I was thinking about how AI is everywhere now—deciding who gets a job, who gets a loan, and even predicting criminal recidivism. But what if the AI is secretly biased? Like, what if it's sexist or racist because of the historical data it learned from? That's terrifying, right? 

So for this project, I built **FairLens**. It's an AI auditing tool. You upload your machine learning model to it, and it runs a bunch of hardcore math on it to check if it's treating everyone fairly. If it's not, it tells you exactly *why* and uses AI to generate a really nice PDF compliance report for you.

### 🛠️ What I used to build this (Tech Stack)
I tried to use modern industry-standard stuff for this:
- **Frontend:** React & Vite. Because nobody has time for slow dev servers.
- **Backend:** Python with FastAPI. It's super fast, type-checked, and awesome for ML.
- **The Brains (ML):** PyTorch, scikit-learn, and XGBoost. 
- **Fairness & Explainability:** IBM's AIF360 (to do the bias math) and SHAP (to figure out what the "black-box" model is actually looking at when making decisions).
- **LLM:** Google's Gemini API. I use this to take all the complicated math and write a plain-English, regulatory-aware compliance report. 
- **Cloud/Database:** Google Cloud Run (for hosting the app) and Firebase (Firestore for the database, Storage for uploading the heavy model files).

### 🚀 How it works
1. **Upload:** You go to the app and upload a trained ML model (like a `.pt` or `.pkl` file) and tell it whether it's for Job Screening or Loan Approvals.
2. **Analysis:** My FastAPI backend grabs it and runs it through AIF360 against demographic data to check for gender bias (using metrics like *Equal Opportunity Difference*).
3. **Explanation:** SHAP jumps in and dissects the model's brain to see which features were most important to its decisions.
4. **Report Generation:** I send all those raw stats and SHAP values to Gemini, and it writes up a full audit report explaining the issues in English.
5. **Results:** Everything gets saved to Firebase, and the React frontend updates in real-time so you can read your results and download your PDF!

### 🎯 What it solves
It basically stops "black box" AI from making unfair decisions. It makes sure that before a company uses an AI to screen resumes or approve mortgages, they can mathematically prove it's compliant with real-world fairness laws (like the EEOC or ECOA). 

Deploying this to Google Cloud Run was an absolute journey with memory limits and Service Account IAM permissions (shoutout to all the `403 Forbidden` errors), but it finally works beautifully! 

Feel free to check out the code!
