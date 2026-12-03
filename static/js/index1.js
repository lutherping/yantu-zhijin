// 页面加载完成后执行
$(window).load(function(){  
    $(".loading").fadeOut();
});

// 获取成都天气信息
function getWeather() {
    $.ajax({
        url: '/api/weather',
        type: 'GET',
        success: function(response) {
            console.log('天气响应:', response);

            // 检查接口返回状态是否正确
            if (response.status === 200 && response.data) {
                const city = response.cityInfo?.city || '';
                const data = response.data;
                const today = Array.isArray(data.forecast) && data.forecast.length > 0 ? data.forecast[0] : null;

                if (today) {
                    // 拼接天气文本
                    const weatherText = `${city} | ${today.type} ${data.wendu}°C`;
                    $('#weather-text').text(weatherText);


                    // 更新天气图标（保持调用一致）
                    updateWeatherIcon(today.type);
                } else {
                    console.log('天气数据为空:', response);
                    $('#weather-text').text('暂无天气数据');
                }
            } 
            else {
                console.log('天气数据格式错误:', response);
                $('#weather-text').text('天气数据格式错误');
            }
        },
        error: function(xhr, status, error) {
            console.log('天气获取失败:', status, error);
            $('#weather-text').text('天气数据获取失败');
        }
    });
}


// 更新天气图标
function updateWeatherIcon(weatherText) {
    let iconClass = 'weather-icon ';
    if (weatherText.includes('晴')) {
        iconClass += 'sunny';
    } else if (weatherText.includes('雨')) {
        iconClass += 'rainy';
    } else if (weatherText.includes('云') || weatherText.includes('阴')) {
        iconClass += 'cloudy';
    } else {
        iconClass += 'default';
    }
    $('#weather-icon').attr('class', iconClass);
}

// 页面自适应
$(document).ready(function(){
    var whei = $(window).width();
    $("html").css({fontSize: whei/20});
    $(window).resize(function(){
        var whei = $(window).width();
        $("html").css({fontSize: whei/20});
    });

    // 获取天气信息
    getWeather();
    // 每半小时更新一次天气
    setInterval(getWeather, 1800000);

    // 调整按钮容器位置
    const buttonContainer = document.querySelector('.button-container');
    if (buttonContainer) {
        buttonContainer.style.top = '20px';
        buttonContainer.style.right = '20px';
    }

    // 为按钮添加点击事件
    $('.nav-btn').click(function() {
        const action = $(this).data('action');
        switch(action) {
            case 'exit':
                window.location.href = '/';
                break;
            case 'video':
                window.location.href = '/video';
                break;
            case 'temp':
                window.location.href = '/temp';
                break;
            case 'ai':
                window.location.href = '/ai';
                break;
        }
    });

    // 初始化图表3
    initChart3();
});

// 创建粒子效果
function createParticles() {
    const particlesContainer = document.getElementById('particles');
    const particleCount = 40; // 增加粒子数量
    
    // 清除现有的粒子
    particlesContainer.innerHTML = '';
    
    // 创建新的粒子
    for (let i = 0; i < particleCount; i++) {
        const particle = document.createElement('div');
        particle.className = 'particle';
        
        // 随机位置，但集中在底部
        const x = Math.random() * window.innerWidth;
        const y = window.innerHeight - Math.random() * (window.innerHeight * 0.3); // 主要在底部生成
        
        // 随机大小（火苗大小）
        const size = Math.random() * 8 + 4; // 更大的粒子
        
        // 随机动画延迟
        const delay = Math.random() * 2;
        
        // 随机动画持续时间
        const duration = Math.random() * 2 + 2;
        
        particle.style.left = `${x}px`;
        particle.style.top = `${y}px`;
        particle.style.width = `${size}px`;
        particle.style.height = `${size}px`;
        particle.style.opacity = Math.random() * 0.3 + 0.5; // 更高的不透明度
        particle.style.animationDelay = `${delay}s`;
        particle.style.animationDuration = `${duration}s`;
        
        particlesContainer.appendChild(particle);
    }
}

// 页面跳转函数
function goToVideoMonitoring() {
    window.location.href = "/index";
}

function goToTemperatureHumidity() {
    window.location.href = "/sensor";
}

function ai() {
    window.location.href = "/ai";
}

function logout() {
    window.location.href = "/logout";
}

// 时间显示函数
function time() {
    clearTimeout(t);
    var dt = new Date();
    var y = dt.getFullYear();
    var mt = dt.getMonth() + 1;
    var day = dt.getDate();
    var h = dt.getHours();
    var m = dt.getMinutes();
    var s = dt.getSeconds();
    document.getElementById("showTime").innerHTML = y + "年" + mt + "月" + day + "日" + "-" + h + "时" + m + "分" + s + "秒";
    t = setTimeout(time, 1000);
}

// 初始化时间显示
var t = setTimeout(time, 1000);

// 页面加载时创建粒子
window.addEventListener('load', function() {
    createParticles();
    
    // 每3秒刷新一次粒子，使动画更流畅
    setInterval(createParticles, 3000);
    
    // 窗口大小改变时重新创建粒子
    window.addEventListener('resize', createParticles);
});

// 初始化图表3的函数
function initChart3() {
    const charts = ['fb1', 'fb2', 'fb3'];
    const values = ['烟雾浓度', '温度', '湿度'];
    
    charts.forEach((chartId, index) => {
        const chart = echarts.init(document.getElementById(chartId));
        const option = {
            series: [{
                type: 'gauge',
                startAngle: 180,
                endAngle: 0,
                min: 0,
                max: 100,
                splitNumber: 10,
                radius: '95%',
                center: ['50%', '45%'],
                axisLine: {
                    lineStyle: {
                        width: 6,
                        color: [
                            [0.3, '#67e0e3'],
                            [0.7, '#37a2da'],
                            [1, '#fd666d']
                        ]
                    }
                },
                pointer: {
                    itemStyle: {
                        color: 'auto'
                    }
                },
                axisTick: {
                    distance: -12,
                    length: 8,
                    lineStyle: {
                        color: '#fff',
                        width: 2
                    }
                },
                splitLine: {
                    distance: -12,
                    length: 20,
                    lineStyle: {
                        color: '#fff',
                        width: 3
                    }
                },
                axisLabel: {
                    color: '#fff',
                    distance: -60,
                    fontSize: 12
                },
                detail: {
                    valueAnimation: true,
                    formatter: values[index] + ': {value}',
                    color: '#fff',
                    fontSize: 13,
                    offsetCenter: [0, '85%'],
                    padding: [0, 0, 10, 0]
                },
                data: [{
                    value: Math.round(Math.random() * 100)
                }]
            }]
        };
        chart.setOption(option);
    });
} 