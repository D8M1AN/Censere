import pandas as pd

from sklearn import preprocessing, impute
from sklearn.model_selection import train_test_split

std_scaler = preprocessing.StandardScaler()
onehot_encoder = preprocessing.OneHotEncoder()
simple_imputer_cat = impute.SimpleImputer(missing_values=pd.NA, strategy='median')
simple_imputer_num = impute.SimpleImputer(missing_values=pd.NA, strategy='mean')

class MegaPipe:

    def __init__(self, df: pd.DataFrame, target: str):

        self.df = df
        self.target = target

    def dropna(df: pd.DataFrame, thresh=0.7):

        return df.dropna(thresh=int(thresh * len(df)), axis=1)

    def train_test_split(df: pd.DataFrame, target):

        X = df.drop(columns=target)
        y = df[target]

        return X, y

    def num_cat(X: pd.DataFrame):

        X_cat = X.select_dtypes(include=['category'])
        X_num = X.select_dtypes(include=['number'])

        return X_cat, X_num

    def impute_X(X_num: pd.DataFrame, X_cat: pd.DataFrame):

        X_num = simple_imputer_num.fit_transform(X.select_dtypes(include=['number']))

        if not X.select_dtypes(include=['category']).empty:
            X_cat = simple_imputer_cat.fit_transform(X.select_dtypes(include=['category']))
            X_cat = onehot_encoder.fit_transform(X_cat)
            X = pd.concat([X_cat, X_num])
        else:
            X = X_num

        return X

    def train_test_split(X: pd.DatFrame, y: pd.DataFrame, test_size=0.7):

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size)

        return X_train, X_test, y_train, y_test

    def scale_x(X_train: pd.DataFrame, X_test: pd.DataFrame):

        std_scaler.fit_transform(X_train)
        X_test = std_scaler.transform(X_test)

        return X_train, X_test
