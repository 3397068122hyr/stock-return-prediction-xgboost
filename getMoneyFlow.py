import tushare as ts
import pandas as pd

#设置参数
CODE = ('300442.SZ')
startDate = "20260101"
endDate   = "20261031"


# 不限制最大列数
pd.set_option('display.max_columns', None)
# 不限制最大行数（可选）
pd.set_option('display.max_rows', None)
# 不限制列宽，不换行省略（可选）
pd.set_option('display.width', None)
# 不限制单元格内容长度（可选）
pd.set_option('display.max_colwidth', None)


def get_moneyflow(ts_code, start_date, end_date):
    """获取个股资金流向数据"""
    df = pro.moneyflow(
        ts_code=ts_code,
        start_date=start_date,
        end_date=end_date,
        fields="ts_code,trade_date,buy_sm_amount,sell_sm_amount,"
               "buy_md_amount,sell_md_amount,buy_lg_amount,sell_lg_amount,"
               "buy_elg_amount,sell_elg_amount,net_mf_amount"
    )
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df = df.sort_values("trade_date").reset_index(drop=True)
    return df

def build_moneyflow_factors(df):
    """构建资金流因子"""
    # 1. 估算当日成交额
    # moneyflow 接口不直接返回成交额，这里用各档买卖金额之和近似
    buy_cols = ["buy_sm_amount", "buy_md_amount", "buy_lg_amount", "buy_elg_amount"]
    sell_cols = ["sell_sm_amount", "sell_md_amount", "sell_lg_amount", "sell_elg_amount"]

    df["total_buy"] = df[buy_cols].sum(axis=1)
    df["total_sell"] = df[sell_cols].sum(axis=1)
    df["est_turnover"] = df["total_buy"] + df["total_sell"]

    # 2. 净流入率：避免大盘股绝对金额天然更大
    df["mf_rate"] = df["net_mf_amount"] / df["est_turnover"]

    # 3. 多日累计净流入
    df["mf_cum_3d"] = df["net_mf_amount"].rolling(3).sum()
    df["mf_cum_5d"] = df["net_mf_amount"].rolling(5).sum()
    df["mf_rate_cum_5d"] = df["mf_rate"].rolling(5).sum()

    # 4. 大单/特大单净流入
    df["lg_net"] = df["buy_lg_amount"] - df["sell_lg_amount"]
    df["elg_net"] = df["buy_elg_amount"] - df["sell_elg_amount"]
    df["big_money_net"] = df["lg_net"] + df["elg_net"]

    # 5. 大单占比：判断是否由大资金主导
    df["big_money_ratio"] = 100 * df["big_money_net"] / df["est_turnover"]

    # 6.量价相关系数
    df['corr_vol_price'] = df['vol'].rolling(10).corr(df['close'])

    return df

def calc_features(df):
    ## 构建若干基础特征因子
    #换手率
    df['turnover_rate'] = df['vol']/(df['float_share']*100000) # 百分比：换手率1%则为1
    # #振幅
    df['amplitude'] =100*((df['high'] - df['low'])/df['pre_close'])
    # #量比
    df['volume_ratio'] = df['vol']/df['vol'].rolling(5).mean()
    # #收盘价与均价偏离度
    df['avg_price'] = df['amount']/df['vol']
    df['close_bias'] = (df['close']-df['avg_price'])/df['avg_price']
    # #价格波动率
    df['volatility'] = df['close'].rolling(10).std()
    # #量价相关系数
    df['corr_vol_price'] = df['vol'].rolling(10).corr(df['close'])

    return df

def generate_signal(df, rate_col="mf_rate", cum_col="mf_cum_5d"):
    """简单信号规则示例"""
    df["signal"] = 0
    df.loc[(df[rate_col] > 0) & (df[cum_col] > 0), "signal"] = 1   # 偏多
    df.loc[(df[rate_col] < 0) & (df[cum_col] < 0), "signal"] = -1  # 偏空
    return df

if __name__ == "__main__":

    ts.set_token('b2597a5c785bc8d3c806fab3701f11563f413930ca9a10d620271e98')
    pro = ts.pro_api()

    # # 获取浦发银行60000.SH的实时分钟数据[需要采购独立权限]
    # df_min = pro.rt_min(ts_code='600000.SH', freq='30MIN')
    # print(df_min[['ts_code','time','close','vol','amount']].tail(2))
    # exit()

    # 获取某只股票的日线数据
    df = pro.daily(ts_code=CODE, start_date=startDate, end_date=endDate)
    df = df.sort_values('trade_date').reset_index(drop=True)
    df1 = pro.bak_basic(ts_code=CODE)
    df1 = df1.sort_values('trade_date').reset_index(drop=True)
    df = pd.merge(df, df1, on=['ts_code', 'trade_date'], how='left', suffixes=('_df', '_df1'))

    # print(df[['trade_date','ts_code','name','float_share']])
    # exit()

    # 获取个股资金流向数据
    df2 = pro.moneyflow(ts_code=CODE, start_date=startDate, end_date=endDate)
    df = pd.merge(df, df2, on=['ts_code', 'trade_date'], how='left', suffixes=('_df', '_df2'))
    # print(df[['trade_date','ts_code','name','float_share','net_mf_amount']])
    # exit()

    df = calc_features(df)
    # print(df[['trade_date', 'ts_code', 'name', 'float_share', 'turnover_rate', 'amplitude',
    #           'volume_ratio', 'close_bias', 'volatility', 'net_mf_amount', 'corr_vol_price']].tail(20))
    # exit()

    df = build_moneyflow_factors(df)
    df = generate_signal(df)

    print(df[["trade_date", 'ts_code', "net_mf_amount", "mf_rate", "mf_cum_5d",
              "big_money_ratio", 'corr_vol_price',"signal"]].tail(20))

