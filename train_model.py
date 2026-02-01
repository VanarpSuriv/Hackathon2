# USAGE
# python train_model.py

from sklearn.preprocessing import LabelEncoder
from sklearn.svm import SVC
import joblib
import pickle
import os

# load the face embeddings
print("[INFO] loading face embeddings...")
with open("output/embeddings.pickle", "rb") as f:
    data = pickle.load(f)

# encode the labels
print("[INFO] encoding labels...")
le = LabelEncoder()
labels = le.fit_transform(data["names"])

# train the face recognition model
print("[INFO] training model...")
recognizer = SVC(C=1.0, kernel="linear", probability=True)
recognizer.fit(data["embeddings"], labels)

# ensure output directory exists
os.makedirs("output", exist_ok=True)

# save the trained model using joblib (SAFE)
print("[INFO] saving recognizer and label encoder...")
joblib.dump(recognizer, "output/recognizer.joblib")
joblib.dump(le, "output/le.joblib")

print("[INFO] training complete.")
