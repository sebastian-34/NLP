import json 
import pandas as pd
import plotly.express as px

class Visualization:
    def __init__(self, data_path):
        self.data_path = data_path
        self.data = None
        self.df = None

    def load_data(self):
        with open(self.data_path, "r") as f:
            self.data = json.load(f)
        self.df = pd.DataFrame(self.data)
        self.df["date"] = pd.to_datetime(self.df["timestamp"])

    def plot_lines(self, lines_to_plot):
        fig = px.line(self.df, x="date", y=lines_to_plot, title="Line Chart")
        fig.show()
# data = json.load(open("C:\\Programs\\NLP\\Project1\\data.json", "r"))
# df = pd.DataFrame(data)
# df["date"] = pd.to_datetime(df["timestamp"])

# print(df)
# lines_to_plot = ["sentiment_score", "reprompt_count", "productivity_score", "prompt_IQ"]
# fig = px.line(df, x="date", y=lines_to_plot, title="Line Chart")
# fig.show()