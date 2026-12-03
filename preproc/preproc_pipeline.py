import pandas as pd

from sklearn import preprocessing, impute
from sklearn.model_selection import train_test_split

# Feature selection comes ONLY from preproc/parameters/parameters.py (via features.py).
from preproc.parameters.features import build_features, drop_sparse

std_scaler = preprocessing.StandardScaler()
onehot_encoder = preprocessing.OneHotEncoder()
simple_imputer_cat = impute.SimpleImputer(missing_values=pd.NA, strategy='most_frequent')
simple_imputer_num = impute.SimpleImputer(missing_values=pd.NA, strategy='mean')

class MegaPipe:

    def __init__(self, df: pd.DataFrame, target: str, thresh=None, test_size=.3, sectors=None):
        """
        thresh  - minimum share of filled rows to keep a feature; None = SELECTION["min_coverage"]
        sectors - sectors whose features to use; None = inferred from the "sic" column
        """

        self.df = df
        self.target = target
        self.thresh = thresh
        self.test_size = test_size
        self.sectors = sectors

    @staticmethod
    def nan_processing(df: pd.DataFrame, target: str):

        return df.dropna(subset=[target])

    @staticmethod
    def x_y_split(df: pd.DataFrame, target: str, sectors=None, thresh=None):

        # X = the dictionary's features only; every other column is dropped.
        X = drop_sparse(build_features(df, sectors=sectors, exclude=[target]), thresh)
        y = df[target]

        return pd.DataFrame(X), pd.DataFrame(y)

    @staticmethod
    def num_cat(X: pd.DataFrame):

        X_cat = X.select_dtypes(include=['category'])
        X_num = X.select_dtypes(include=['number'])

        return pd.DataFrame(X_cat), pd.DataFrame(X_num)

    @staticmethod
    def impute_X(X_num: pd.DataFrame, X_cat: pd.DataFrame):

        X_num = X_num.astype(float).fillna(X_num.mean())

        if not X_cat.empty:

            X_cat = pd.get_dummies(X_cat.fillna('missing'))

            return pd.concat([X_num, X_cat], axis=1).astype(float)

        else:
            return X_num

    @staticmethod
    def train_test_splits(X: pd.DataFrame, y: pd.DataFrame, test_size=0.3):

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size)

        return X_train, X_test, y_train, y_test

    @staticmethod
    def scale_x(X_train: pd.DataFrame, X_test: pd.DataFrame):

        X_train = std_scaler.fit_transform(X_train)
        X_test = std_scaler.transform(X_test)

        return X_train, X_test

    def preprocess(self):

        df = MegaPipe.nan_processing(self.df, self.target)

        X, y = MegaPipe.x_y_split(df, self.target, self.sectors, self.thresh)

        X_cat, X_num = MegaPipe.num_cat(X)

        X = MegaPipe.impute_X(X_num, X_cat)

        X_train, X_test, y_train, y_test = MegaPipe.train_test_splits(X, y, self.test_size)

        X_train, X_test = MegaPipe.scale_x(X_train, X_test)

        return X_train, X_test, y_train, y_test
