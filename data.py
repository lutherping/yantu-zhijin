#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# @Time : 2020/8/26 14:48
# @Author : way
# @Site : 
# @Describe: 智慧消防数据可视化系统数据源

class SourceDataDemo:

    def __init__(self):
        self.title = '焰途智引数据可视化监控平台'
        self.counter = {'name': '消防监控总面积（㎡）', 'value': 12800}
        self.counter2 = {'name': '消防监控点位总数', 'value': 156}
        self.echart1_data = {
            'title': '消防安全隐患分类统计',
            'data': [
                {"name": "电气线路", "value": 42},
                {"name": "易燃易爆", "value": 38},
                {"name": "通道堵塞", "value": 35},
                {"name": "设备故障", "value": 28},
               # {"name": "可燃气体泄漏", "value": 25},
                {"name": "消防栓异常", "value": 20},
                {"name": "其他", "value": 15},
            ]
        }
        self.echart2_data = {
            'title': '消防设备分布情况',
            'data': [
                {"name": "办公区", "value": 45},
                {"name": "教学楼", "value": 38},
             #   {"name": "仓储区", "value": 32},
                {"name": "实验室", "value": 18},
                {"name": "配电室", "value": 12},
                {"name": "机房", "value": 8},
                {"name": "其他区域", "value": 3},
            ]
        }
        self.echarts3_1_data = {
            'title': '办公区',
            'data': [
                {"name": "温度(℃)", "value": 24},
                {"name": "湿度(%)", "value": 55},
                {"name": "烟雾浓度", "value": 15},
                {"name": "可燃气体", "value": 8},
                {"name": "电流负载", "value": 45},
            ]
        }
        self.echarts3_2_data = {
            'title': '教学楼',
            'data': [
                {"name": "温度(℃)", "value": 28},
                {"name": "湿度(%)", "value": 48},
                {"name": "烟雾浓度", "value": 22},
                {"name": "可燃气体", "value": 12},
                {"name": "电流负载", "value": 75},
            ]
        }
        self.echarts3_3_data = {
            'title': '实验室',
            'data': [
                {"name": "温度(℃)", "value": 22},
                {"name": "湿度(%)", "value": 52},
                {"name": "烟雾浓度", "value": 18},
                {"name": "可燃气体", "value": 15},
                {"name": "电流负载", "value": 35},
            ]
        }
        self.echart4_data = {
            'title': '24小时温度湿度趋势',
            'data': [
                {"name": "平均温度", "value": [22, 21, 21, 20, 20, 21, 23, 25, 26, 27, 28, 29, 28, 27, 26, 25, 24, 24, 23, 23, 22, 22, 21, 21]},
                {"name": "平均湿度", "value": [55, 56, 56, 57, 57, 56, 54, 52, 50, 48, 45, 43, 44, 46, 48, 50, 51, 52, 53, 54, 54, 55, 55, 55]},
            ],
            'xAxis': [f'{hour:02d}:00' for hour in range(24)],
        }

        self.echart5_data = {
            'title': '各区域火灾风险等级',
            'data': [
                {"name": "办公区", "value": 25},
                {"name": "教学楼", "value": 68},
                #{"name": "仓储区", "value": 45},
                {"name": "实验室", "value": 55},
                {"name": "配电室", "value": 72},
                {"name": "机房", "value": 38},
                {"name": "其他", "value": 20},
            ]
        }
        self.echart6_data = {
            'title': '消防设备状态监控',
            'data': [
                {"name": "消防栓系统", "value": 98, "value2": 2, "color": "01", "radius": ['59%', '70%']},
                {"name": "烟感报警器", "value": 95, "value2": 5, "color": "02", "radius": ['49%', '60%']},
                {"name": "喷淋系统", "value": 92, "value2": 8, "color": "03", "radius": ['39%', '50%']},
                {"name": "手持灭火器", "value": 96, "value2": 4, "color": "04", "radius": ['29%', '40%']},
                {"name": "应急照明", "value": 94, "value2": 6, "color": "05", "radius": ['20%', '30%']},
            ]
        }
        self.map_1_data = {
            'title': '消防重点区域分布',
            'symbolSize': 100,
            'data': [
                {'name': '主厂房', 'value': 100},
                {'name': '化学品仓库', 'value': 85},
                {'name': '配电中心', 'value': 75},
                {'name': '研发大楼', 'value': 60},
            ]
        }

    @property
    def echart1(self):
        data = self.echart1_data
        echart = {
            'title': data.get('title'),
            'xAxis': [i.get("name") for i in data.get('data')],
            'series': [i.get("value") for i in data.get('data')]
        }
        return echart

    @property
    def echart2(self):
        data = self.echart2_data
        echart = {
            'title': data.get('title'),
            'xAxis': [i.get("name") for i in data.get('data')],
            'series': [i.get("value") for i in data.get('data')]
        }
        return echart

    @property
    def echarts3_1(self):
        data = self.echarts3_1_data
        echart = {
            'title': data.get('title'),
            'xAxis': [i.get("name") for i in data.get('data')],
            'data': data.get('data'),
        }
        return echart

    @property
    def echarts3_2(self):
        data = self.echarts3_2_data
        echart = {
            'title': data.get('title'),
            'xAxis': [i.get("name") for i in data.get('data')],
            'data': data.get('data'),
        }
        return echart

    @property
    def echarts3_3(self):
        data = self.echarts3_3_data
        echart = {
            'title': data.get('title'),
            'xAxis': [i.get("name") for i in data.get('data')],
            'data': data.get('data'),
        }
        return echart

    @property
    def echart4(self):
        data = self.echart4_data
        echart = {
            'title': data.get('title'),
            'names': [i.get("name") for i in data.get('data')],
            'xAxis': data.get('xAxis'),
            'data': data.get('data'),
        }
        return echart

    @property
    def echart5(self):
        data = self.echart5_data
        echart = {
            'title': data.get('title'),
            'xAxis': [i.get("name") for i in data.get('data')],
            'series': [i.get("value") for i in data.get('data')],
            'data': data.get('data'),
        }
        return echart

    @property
    def echart6(self):
        data = self.echart6_data
        echart = {
            'title': data.get('title'),
            'xAxis': [i.get("name") for i in data.get('data')],
            'data': data.get('data'),
        }
        return echart

    @property
    def map_1(self):
        data = self.map_1_data
        echart = {
            'title': data.get('title'),
            'symbolSize': data.get('symbolSize'),
            'data': data.get('data'),
        }
        return echart


class SourceData(SourceDataDemo):

    def __init__(self):
        """
        按照 SourceDataDemo 的格式覆盖数据即可
        """
        super().__init__()
        self.title = '焰途智引数据可视化监控平台'