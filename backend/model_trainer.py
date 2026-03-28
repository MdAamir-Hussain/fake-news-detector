"""
ML Training Pipeline
Downloads dataset, preprocesses, trains 3 models, evaluates, saves best.
"""

import os
import io
import json
import zipfile
import warnings
import requests
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import joblib
from pathlib import Path
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score,
    f1_score, confusion_matrix, classification_report,
)

from preprocessor import TextPreprocessor

warnings.filterwarnings('ignore')

BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"
DATA_DIR.mkdir(exist_ok=True)
MODEL_DIR.mkdir(exist_ok=True)

# ── Dataset helpers ──────────────────────────────────────────────────────────

SMS_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/00228/smsspamcollection.zip"

SAMPLE_DATA = [
    # SPAM samples
    ("spam", "WINNER!! You have been selected for a £1,000 prize. Call 09061701461 to claim your award. T&C apply."),
    ("spam", "Free entry in 2 a weekly competition. Text WIN to 80085 now! 18+ TsCs apply."),
    ("spam", "Congratulations! You've won a FREE iPhone 15. Click here to claim: http://fake-prize.com"),
    ("spam", "URGENT: Your account has been suspended. Verify now: http://phish-site.net"),
    ("spam", "You are a WINNER of our monthly draw. Reply YES to claim your £5000 prize."),
    ("spam", "SIX chances to win CASH! From 100 to 20,000 pounds txt> CSH11 and send to 87575."),
    ("spam", "Had your mobile 11 months or more? You are entitled to update to the latest colour mobiles."),
    ("spam", "IMPORTANT - You could be entitled up to £3,160 in compensation from mis-sold PPI."),
    ("spam", "Congratulations ur awarded 500 of CD vouchers or 125gift guaranteed & Free entry 2 100 wkly draw."),
    ("spam", "FREE MESSAGE: We are trying to contact U. Our records indicate your mobile number maybe awarded."),
    ("spam", "Call me back ASAP! Win a £1000 cash prize by texting CASH to 84484. Cost 50p/msg."),
    ("spam", "This is the 2nd time we have tried to contact u. U have won the £750 Pound prize."),
    ("spam", "Sunshine Quiz! Win a super Sony DVD recorder if u know which country the Algarve is in? Is it a) Portugal b) Spain c) Italy?"),
    ("spam", "Todays Voda numbers ending 7634 are selected to receive a $350 award. Text CLAIM to 81010."),
    ("spam", "You have an important customer service announcement. Dial 0800-6737-100 now."),
    ("spam", "Buy cheap Viagra, Cialis, Levitra online. No prescription needed. 80% off retail."),
    ("spam", "Make $500-1000 per day working from home! No experience needed. Limited spots available!"),
    ("spam", "EARN MONEY FAST! Join our MLM scheme and earn passive income from day one!"),
    ("spam", "Your PayPal account has been limited. Verify: http://paypal-secure-login.fake.com"),
    ("spam", "BANK ALERT: Unusual activity detected. Login immediately: http://bank-verify.scam.com"),
    ("spam", "Get a personal loan of up to £25000 with no credit checks! Apply now at our website."),
    ("spam", "Your subscription is expiring. Renew now to avoid service interruption. Click here!"),
    ("spam", "You've been pre-approved for a $50,000 loan. No credit check required. Act now!"),
    ("spam", "FINAL NOTICE: You owe $500 in back taxes. Call 1-800-TAX-SCAM immediately."),
    ("spam", "Lose 30 lbs in 30 days with our miracle diet pill! 100% guaranteed or money back!"),
    # HAM samples
    ("ham", "Hey, are you free for lunch tomorrow? I was thinking we could try that new Italian place."),
    ("ham", "Don't forget about the meeting at 3pm today. We'll be in conference room B."),
    ("ham", "I'll be home late tonight, traffic is terrible on the highway. Don't wait up."),
    ("ham", "Can you pick up some milk and eggs on your way home? We're out of both."),
    ("ham", "The project deadline has been moved to Friday. Please update your schedules accordingly."),
    ("ham", "Happy birthday! Hope you have a wonderful day. Looking forward to celebrating with you!"),
    ("ham", "Just finished the report you asked for. I've sent it to your email. Let me know if you need changes."),
    ("ham", "The kids are already in bed. Give me a call when you get a chance."),
    ("ham", "I'm at the grocery store, do you need anything? I'm grabbing dinner ingredients."),
    ("ham", "Meeting was cancelled today. We'll reschedule for next week. Check your calendar."),
    ("ham", "Thanks for helping me move last weekend. I really appreciate it! Dinner is on me."),
    ("ham", "Just checking in. How are you feeling? I heard you weren't well yesterday."),
    ("ham", "The train is delayed by 20 minutes. I'll be a bit late to the station."),
    ("ham", "Mom called and wants us to come for Sunday dinner. Are you available this weekend?"),
    ("ham", "I found a great recipe for the dish you were asking about. I'll share it with you later."),
    ("ham", "The quarterly results are in. We exceeded our targets by 15%. Great work team!"),
    ("ham", "Can you review the attached document and give me your feedback by end of day?"),
    ("ham", "Hi, this is a reminder about your dentist appointment tomorrow at 2pm."),
    ("ham", "The package you ordered has been delivered. Please check your front door."),
    ("ham", "Great game last night! Can't believe the overtime finish. We should watch the next one together."),
    ("ham", "I've attached the invoice for your review. Payment is due within 30 days."),
    ("ham", "The conference was fantastic. I learned so much and met some amazing people."),
    ("ham", "Sorry I missed your call. I was in a meeting. I'll call you back after 5pm."),
    ("ham", "Looking forward to the team outing on Friday! Should be a great time."),
    ("ham", "Your flight is confirmed for next Tuesday. Check-in opens 24 hours before departure."),
]


def download_sms_dataset() -> pd.DataFrame | None:
    """Try to download the UCI SMS Spam Collection dataset."""
    local_file = DATA_DIR / "SMSSpamCollection"
    if local_file.exists():
        print("  Found existing SMS dataset.")
        df = pd.read_csv(local_file, sep='\t', header=None, names=['label', 'text'])
        return df

    print("  Downloading SMS Spam Collection from UCI ML Repository...")
    try:
        resp = requests.get(SMS_URL, timeout=30)
        resp.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            with zf.open('SMSSpamCollection') as f:
                content = f.read().decode('utf-8')
        with open(local_file, 'w', encoding='utf-8') as f:
            f.write(content)
        df = pd.read_csv(io.StringIO(content), sep='\t', header=None, names=['label', 'text'])
        print(f"  Downloaded {len(df)} samples.")
        return df
    except Exception as e:
        print(f"  Download failed: {e}")
        return None


def load_dataset() -> pd.DataFrame:
    """Load dataset: UCI download → local CSV → built-in sample."""
    # Try UCI download
    df = download_sms_dataset()
    if df is not None and len(df) > 100:
        return df

    # Try user-provided CSV
    for fname in ['dataset.csv', 'spam.csv', 'fake_news.csv']:
        fpath = DATA_DIR / fname
        if fpath.exists():
            print(f"  Loading {fname}...")
            try:
                df = pd.read_csv(fpath)
                if 'label' in df.columns and 'text' in df.columns:
                    return df
            except Exception:
                pass

    # Fall back to built-in samples
    print("  Using built-in sample dataset.")
    rows = [{"label": label, "text": text} for label, text in SAMPLE_DATA]
    return pd.DataFrame(rows)


# ── Training pipeline ────────────────────────────────────────────────────────

def build_pipelines() -> dict:
    """Return dict of model name → sklearn Pipeline."""
    tfidf_params = dict(
        max_features=10_000,
        ngram_range=(1, 2),
        sublinear_tf=True,
        min_df=2,
    )
    return {
        "Logistic Regression": Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf",   LogisticRegression(max_iter=1000, C=1.0, random_state=42)),
        ]),
        "Naive Bayes": Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf",   MultinomialNB(alpha=0.1)),
        ]),
        "Random Forest": Pipeline([
            ("tfidf", TfidfVectorizer(**tfidf_params)),
            ("clf",   RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1)),
        ]),
    }


def evaluate_model(name: str, pipeline, X_test, y_test, classes: list[str]) -> dict:
    """Return evaluation metrics dict for a fitted pipeline."""
    y_pred = pipeline.predict(X_test)
    proba  = pipeline.predict_proba(X_test)

    metrics = {
        "model_name": name,
        "accuracy":   round(accuracy_score(y_test, y_pred), 4),
        "precision":  round(precision_score(y_test, y_pred, average='weighted'), 4),
        "recall":     round(recall_score(y_test, y_pred, average='weighted'), 4),
        "f1_score":   round(f1_score(y_test, y_pred, average='weighted'), 4),
    }

    print(f"\n{'='*50}")
    print(f"  {name}")
    print(f"{'='*50}")
    for k, v in metrics.items():
        if k != "model_name":
            print(f"  {k:<12}: {v:.4f}")
    print("\n  Classification Report:")
    print(classification_report(y_test, y_pred, target_names=classes))

    # Confusion matrix plot
    cm = confusion_matrix(y_test, y_pred)
    fig, ax = plt.subplots(figsize=(5, 4))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=classes, yticklabels=classes, ax=ax)
    ax.set_title(f'Confusion Matrix — {name}')
    ax.set_ylabel('True Label')
    ax.set_xlabel('Predicted Label')
    plt.tight_layout()
    safe_name = name.replace(' ', '_').lower()
    fig.savefig(MODEL_DIR / f"confusion_matrix_{safe_name}.png", dpi=120)
    plt.close(fig)

    return metrics


def plot_comparison(results: list[dict]) -> None:
    """Bar chart comparing all models across metrics."""
    metric_keys = ['accuracy', 'precision', 'recall', 'f1_score']
    names = [r['model_name'] for r in results]
    x = np.arange(len(metric_keys))
    width = 0.25

    fig, ax = plt.subplots(figsize=(10, 6))
    for i, r in enumerate(results):
        vals = [r[k] for k in metric_keys]
        bars = ax.bar(x + i * width, vals, width, label=r['model_name'])
        for bar, val in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.005,
                    f'{val:.3f}', ha='center', va='bottom', fontsize=8)

    ax.set_title('Model Comparison', fontsize=14)
    ax.set_xticks(x + width)
    ax.set_xticklabels([k.replace('_', ' ').title() for k in metric_keys])
    ax.set_ylim(0, 1.1)
    ax.legend()
    ax.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    fig.savefig(MODEL_DIR / "model_comparison.png", dpi=120)
    plt.close(fig)
    print("\n  Saved model_comparison.png")


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "="*60)
    print("  FAKE NEWS / SPAM DETECTION - MODEL TRAINER")
    print("="*60)

    # 1. Load & prepare data
    print("\n[1/5] Loading dataset...")
    df = load_dataset()
    df = df.dropna(subset=['text', 'label'])
    df['text'] = df['text'].astype(str)

    # Normalise labels to 0/1
    label_map: dict = {}
    unique = sorted(df['label'].unique())
    if set(unique) <= {0, 1}:
        label_map = {0: 'ham', 1: 'spam'}
        classes = ['ham', 'spam']
    elif set(unique) <= {'ham', 'spam'}:
        df['label'] = df['label'].map({'ham': 0, 'spam': 1})
        label_map = {0: 'ham', 1: 'spam'}
        classes = ['ham', 'spam']
    elif set(unique) <= {'FAKE', 'REAL', 'fake', 'real', 0, 1}:
        df['label'] = df['label'].map(
            {'FAKE': 1, 'fake': 1, 'REAL': 0, 'real': 0, 0: 0, 1: 1}
        )
        label_map = {0: 'real', 1: 'fake'}
        classes = ['real', 'fake']
    else:
        # Encode whatever we have
        from sklearn.preprocessing import LabelEncoder
        le = LabelEncoder()
        df['label'] = le.fit_transform(df['label'])
        classes = list(le.classes_)
        label_map = {i: c for i, c in enumerate(classes)}

    print(f"  Samples: {len(df)}")
    print(f"  Classes: {classes}")
    print(f"  Distribution:\n{df['label'].value_counts().to_string()}")

    # 2. Preprocess
    print("\n[2/5] Preprocessing text...")
    preprocessor = TextPreprocessor()
    df['processed'] = df['text'].apply(preprocessor.preprocess)
    print("  Done.")

    # 3. Split
    print("\n[3/5] Splitting data (80/20)...")
    X_train, X_test, y_train, y_test = train_test_split(
        df['processed'], df['label'],
        test_size=0.2, random_state=42, stratify=df['label']
    )
    print(f"  Train: {len(X_train)} | Test: {len(X_test)}")

    # 4. Train & evaluate
    print("\n[4/5] Training models...")
    pipelines = build_pipelines()
    results   = []
    trained   = {}

    for name, pipe in pipelines.items():
        print(f"\n  Training {name}...")
        pipe.fit(X_train, y_train)
        metrics = evaluate_model(name, pipe, X_test, y_test, classes)
        results.append(metrics)
        trained[name] = pipe

    plot_comparison(results)

    # 5. Save best model
    print("\n[5/5] Saving best model...")
    best = max(results, key=lambda r: r['f1_score'])
    best_model = trained[best['model_name']]

    joblib.dump(best_model, MODEL_DIR / "best_model.joblib")

    info = {
        **best,
        "classes": classes,
        "label_map": {str(k): v for k, v in label_map.items()},
        "train_samples": len(X_train),
        "test_samples":  len(X_test),
        "all_results": results,
    }
    with open(MODEL_DIR / "model_info.json", 'w') as f:
        json.dump(info, f, indent=2)

    print(f"\n  Best model  : {best['model_name']}")
    print(f"  Accuracy    : {best['accuracy']:.4f}")
    print(f"  F1-score    : {best['f1_score']:.4f}")
    print(f"\n  Saved -> models/best_model.joblib")
    print(f"  Saved -> models/model_info.json")
    print("\n" + "="*60)
    print("  Training complete! Start the API: uvicorn backend.main:app --reload")
    print("="*60 + "\n")


if __name__ == "__main__":
    main()
