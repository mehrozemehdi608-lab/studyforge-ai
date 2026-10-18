DEMO_TITLE = 'Foundations of machine learning'
DEMO_PAGES = ["""Foundations of machine learning
Supervised learning is learning a mapping from labeled input-output examples.
Unsupervised learning is finding structure in data without labeled target outputs.
Classification is predicting a discrete category or class label.
Regression is predicting a continuous numerical value.
""", """Model evaluation
Overfitting is fitting training data so closely that performance on unseen data suffers.
A validation set is a held-out dataset used to select models or tune hyperparameters.
A test set is a held-out dataset used for final evaluation after model selection.
Regularization is a technique that constrains model complexity to reduce overfitting.
"""]
# Author-curated educational demo notes, not an excerpt from an uploaded lecture.
# Reference: https://scikit-learn.org/stable/supervised_learning.html
# Reference: https://scikit-learn.org/stable/modules/cross_validation.html
# Each answer is a verbatim definition in DEMO_PAGES. Prompts are author-curated.
DEMO_PROMPTS = {
    'Supervised learning': 'Which description matches learning from labeled examples?',
    'Unsupervised learning': 'Which approach looks for structure without labeled target outputs?',
    'Classification': 'Which task predicts a discrete class?',
    'Regression': 'Which task predicts a continuous number?',
    'Overfitting': 'What does it mean for a model to overfit?',
    'A validation set': 'What is the purpose of a validation set?',
    'A test set': 'What is the purpose of a test set?',
    'Regularization': 'Which description explains regularization?',
}
