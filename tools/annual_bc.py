"""Proposed 216-session annual plan; not an official publisher allocation."""
import copy,json,datetime,hashlib,subprocess,tempfile,shutil,os
from pathlib import Path
from collections import Counter
from build_kp2027_bc_sjkc_y1 import rph_word,validate_pdf,load,para,setup,FONT
from docx import Document
from docx.shared import Mm,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

# Each item is a distinct second application of the specific core content.
PRACTICE="""根据抽到的老师、同学角色卡，独立完成两轮不同称呼的问候
听三条校园地点线索后，在空白校园示意图中贴对三个地点
轮流担任校园小导游并就两处地点各完成一次问答
听六个单韵母打乱顺序的录音，正确选出至少四张对应卡
抽取带调单韵母卡，正确读出至少五张并区分声调
用声调转盘选六张音卡，读出至少五个带调音
根据教师发音，在四对声母卡中正确找出三对
用b p m f和已学韵母组成音节，正确拼读五个
用d t n l和已学韵母组成音节，正确拼读五个
从g k h音节卡中抽四张并正确拼读
从j q x和ü相关拼音卡中正确拼读五个
从zh ch sh r卡与韵母卡组合中正确读出四个音节
辨别平舌音卡，正确拼读五个含z c s的音节
把y w音节卡分类后正确读出其中五张
用拍手接龙节奏诵读“四和十”并读清四和十
使用坐姿和握笔检查卡，独立调整并示范两项正确姿势
根据笔画起止点提示在田字格写对四种基本笔画
将八张数字汉字卡与随机数量图卡一一配对并认读
在无描红的田字格中规范写三个已学数字汉字
与同伴分句轮读山村韵文，独立完整诵读
依据五个自然物图形回忆并读出对应象形字
完成身体图拼贴并认读四个相应部位的汉字
用拆分的部件卡拼出三个已学字并说明字义
独立书写三个图文字并对照田字格范字修改一处
把六张字卡按口或手部件分类，至少四张正确
选三个部件相同的汉字，读音并用图卡区分字义
以小组接龙再独立诵读小青蛙韵文并读准三个重点词
独立写三个已学部件字，再对照范字改正一处
在未标文字的地图上放置四张场所词卡并正确认读
交换问路者和指路者角色，完成两轮不同路线的问答
以模拟购物篮图卡为线索，正确认读四个商品词
听同伴读三个地点描述，选对地点并复述关键词
从故事图找出小猫不见的事件、人物和安全决定
将三张故事事件卡重排后，用完整句复述并表达感受
用模拟陌生人求助情境卡，礼貌且明确拒绝并向可信成人求助两次
阅读教师原创安全图画书，找出两组图文对应线索并说故事大意
录制或现场朗读三个保健句段，语音语调适当
用身体保健图卡向同伴用完整句介绍两种防护方法
配合洗手动作节奏独立诵读洗手韵文
听洗手步骤后自行摆出至少三幅有序图卡
用轻重音和停顿诵读家主题童诗，表现温暖感情
制作家庭温暖时刻小卡片，用图和至少两个已学词记录
听两种语气的英雄主题句子并辨别两种情感，再朗读指定句段
在两个汉字练习样例中找出笔顺问题并独立修正
依据交换友情的故事图说明小兔子做牌子的原因和交友办法
听一段同主题友情小故事并准确回答人物、事件两项信息
用朋友组合图卡配对三组，并按节奏独立诵读童诗
用两张交友场景卡连续完成两轮有回应的对话
尝试轻快语气和恰当停顿诵读快乐颜色童诗
从颜色卡选择一种，用完整句分享一次快乐经历
听三种情感的短句，依据语气及表情选择三个情绪图
用图和已学词制作情绪调节提示卡，标注一种感受和方法
根据日记的物品图说明想买和实际购买的物品
听四项新物品的用途，将它们分为想要和需要
和同伴模拟储蓄小计划，完成两轮有关省钱办法的问答
用交通规则动作配合节奏诵读并说清两条规则
听三条交通标志谜语，选对对应标志卡
把三张交通工具词卡与不同年代的图正确配对并读出
排列安全回家路线图，用完整句讲述一次安全回家的经历
依据红树林文本图找出人物、动物与一项感受，并口头说明
听红树林导览的三条独立信息，选出对应三幅图片
以景点卡为提示，用完整句介绍红树林的一个景点和活动
观察保护自然的两幅行为图，写一个完整句和句号
选三张风的情境图，读出对应句子并运用恰当语调
用风吹树叶和旗帜的图示，用完整句说明两种现象
以雨点动作与节奏诵读童诗，说明两项变化
听水汽变化的简短说明，将三张过程图按序排列
用观察天气图写两个完整句并独立检查标点
阅读梦想故事的两段图文，找出两种职业及人物感受
用校园科技情境卡讨论合理使用人工智能并完成两轮对话
把an in un ian音节卡重新组合并正确读五个
用学过的字词写一条想念亲人的完整句并检查句号
阅读不同食材的故事图，说明三种食材的特点及大意
听四个食物线索，正确从六张图片中找出至少三种
抽取混排ei ie en音节卡并正确拼读五张
配合停顿和重音独立朗读猫山王主题拓展韵文
将四张动物名称卡贴到对应身份证插图并准确读出
据动物身份图提出两个新问题并回应同伴猜测
用一个完整句写下喜欢的动物和理由，检查句号
伴随轻拍节奏诵读小剪刀韵文并指出三种图案
展示剪纸草图，用完整句描述自己的剪纸构想
依据图画顺序说明墨滴如何逐步形成春天景象
听四个不同方向指令，在桌面图卡上正确完成至少三个移动动作
阅读蚂蚁故事图文并说明留下气味的原因及主要信息
用蚂蚁路径图，用完整句向同伴说明找路的经过
朗读含“就像”的三个例句并根据新图片仿说一句
观察一种自然现象，写一个完整疑问句并正确加问号""".splitlines()

TRANSFER="""向同伴介绍一种快乐颜色，用恰当节奏独立读一段同主题短诗
看一幅不同的生活情境图，用完整句介绍快乐经历及发生地点
聆听同一短句的三种语气，依据语调给出对应情绪
画出面对生气或难过时的一种调节办法，并标注已学词记录感受
借日记内容说明想买的物品和必须购买物品的不同
听四项社区购买情境并按所听信息分类三项以上
在模拟小商店角色扮演中讨论如何存钱并完成两轮回应
用交通安全情境卡选择并诵读对应韵文，口述两条规则
听四个交通警示信息并把至少三张标志卡配到正确场景
从四个交通工具字词中认读至少三个，并指认实物图
用完整句向新同学讲解本人安全回家的一段经历
用文本证据说明红树林游览的主要情节及人物感受
听一段新的红树林看护介绍，正确指认三项主要信息
给同伴担任红树林小导游，用完整句说明一处景点和一项活动
写一条保护自然的宣传句，句子意义完整并使用合适标点
选择风声不同的情境，以适当语调朗读三个句子
从观察图选择两种物体并用完整句说明风的影响
独立诵读雨点韵文并描述两个雨点变化
听教师介绍雨形成中的三个过程，独立复排图卡
观察两幅天空图并用两个完整句记录不同天气
根据梦想故事中人物与事件说明两种职业及感受变化
在模拟课堂情境谈论科技工具的用途，连续回应两次
用已学声母和an in un ian组成五个音节并正确拼读
写一个完整句表达对远方朋友的想念并正确标点
根据食材故事情节说明三种食材的作用和故事大意
听食物口头谜语并正确辨认四种中的三种
独立从混合韵母卡中正确拼读五个ei ie en音节
以不同速度试读猫山王拓展韵文后按恰当节奏诵读
认读四个动物名称并与四种特征插图配对
在动物猜谜游戏中提两个明确问题并回应同伴
仿照已学句式写一种喜欢的动物和一个理由，检查标点
选三个剪纸图形进行韵文节奏表演并独立诵读
用完整句与同伴介绍剪纸图案、构想和用途
依据三幅墨画过程图说出墨滴变成春天景象的经过
听同伴口述四条方向指令，正确执行至少三条
依据蚂蚁路径图说明故事的因果与主要信息
用完整句讲述蚂蚁如何沿气味小路返回窝
借自然情境图朗读“就像”例句并仿说一个新句
从生活小实验图中选一项，写一个完整疑问句并使用问号""".splitlines()
assert len(PRACTICE)==87 and len(TRANSFER)==39,(len(PRACTICE),len(TRANSFER))
METHOD={
'1':'听辨','2':'口语交流','3':'阅读与认读','4':'书写与表达'}
def new_activity(base,task,kind):
    c=copy.deepcopy(base);sp=c['sp'][0];prefix=METHOD[sp[0]]
    c['title']=base['title']+'：'+kind
    c['objective']=task;c['success_criteria']=task
    intro='回顾课本对应内容与上节学习成果，学生指出一个已掌握的线索'
    if sp.startswith('1.'): demo='教师用不同顺序或语调呈现与本课题有关的听辨材料；先示范一次听后回应'
    elif sp.startswith('2.'): demo='教师示范本课题的完整表达或应答，师生比较适当的称呼、句式或语气'
    elif sp.startswith('3.1.1'):demo='教师以本课题的拼音卡示范一个易混音节，学生比较声母、韵母或声调'
    elif sp.startswith('3.1.2'):demo='教师示范按图形、部件或意义进行本课的字词配对，学生读出对应字词'
    elif sp.startswith('3.4.'):demo='教师示范课本相应句段的语音、停顿和节奏，学生对比两种读法'
    elif sp.startswith('3.'):demo='教师指导回到课本或本课补充图文，圈出一个支持回答的情节线索'
    elif sp.startswith('4.1.'):demo='教师展示本课指定汉字或姿势示范，学生在范例中辨认需注意的规范'
    else:demo='教师根据本课情境示范图文记录或完整句，学生口述自己的构想'
    c['activity']=[{'stage':'导入','text':intro},{'stage':'发展','text':demo},{'stage':'实践与评价','text':'利用本课相关材料完成任务：'+task+'；同伴核对达标证据'},{'stage':'总结','text':'学生展示一项任务成果；教师记录达标情况并针对一个困难安排补练'}]
    c['assessment']={'method':'课堂'+prefix+'表现或作品检查','evidence':task}
    c['duration_status']='cikgulaju_proposed_not_official'
    return c
def annual():
    _,rows,sk,sp=load();out=[]
    for r in rows:
        i=r['pdp'];half=1 if i<=48 else 2
        candidates=[('core',copy.deepcopy(r)),('practice',new_activity(r,PRACTICE[i-1],'巩固练习'))]
        if half==2:candidates.append(('transfer',new_activity(r,TRANSFER[i-49],'应用提升')))
        for kind,c in candidates:
            c.update(core_id=i,kind=kind,half=half,pdp=len(out)+1);out.append(c)
    for i,task,name in [(72,'用所学词写一个表达感受的完整句及一个记录见闻的完整句，并检查标点','书面表达综合复习'),(84,'根据蚂蚁故事的图文说明主要情节、事件因果及角色感受','阅读综合复习'),(78,'用已学话题卡和同伴提出两项相关问题并连续作出两次适当回应','口语综合复习')]:
        c=new_activity(rows[i-1],task,name);c.update(core_id=i,kind='review',half=2,pdp=len(out)+1);out.append(c)
    out.sort(key=lambda c:(c['core_id'],{'core':0,'practice':1,'transfer':2,'review':3}[c['kind']]))
    for i,c in enumerate(out,1):c['pdp']=i
    assert len(out)==216
    assert Counter(c['half'] for c in out)=={1:96,2:120}
    assert all(c['half']==2 for c in out if '4.3.1' in c['sp'])
    assert len({c['title'] for c in out})==216
    assert len({c['objective'] for c in out})>=212
    assert {s for c in out for s in c['sp']}==set(sp)
    for c in out:
        assert c['printed_pages']==rows[c['core_id']-1]['printed_pages']
        c['nominal_block']=(c['pdp']-1)//6+1 if c['half']==1 else (c['pdp']-97)//6+18
        c['nominal_slot']=(c['pdp']-1)%6+1
    # Calendar date anchors are common nominal Monday-Friday ranges, not an exact
    # state-school timetable. Group A's Sunday-Thursday may differ.
    start=datetime.date(2027,1,4)
    blocks1=[start+datetime.timedelta(weeks=i) for i in range(19) if i not in (5,9)]
    start=datetime.date(2027,6,7)
    blocks2=[start+datetime.timedelta(weeks=i) for i in range(22) if i!=12]
    assert len(blocks1)==17 and len(blocks2)==21
    blocks=blocks1+blocks2
    for c in out:
        d=blocks[c['nominal_block']-1]
        c['date_anchor_start']=str(d);c['date_anchor_end']=str(d+datetime.timedelta(days=4))
    return out,sk,sp
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('--output',type=Path,required=True);args=a.parse_args();p=args.output.resolve();p.mkdir(parents=True,exist_ok=True)
    rows,sk,sp=annual()
    d={'status':'DRAFT_ACADEMIC_HOLD','official_annual_allocation_verified':False,'weekly_periods':12,'session_duration_assumption_minutes':60,'nominal_ceiling':228,'proposed_sessions':216,'reserve_slots':12,'first_half':96,'second_half':120,'lessons':rows}
    (p/'annual_bank.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    print('ANNUAL_DRAFT_OK',len(rows),Counter(r['kind'] for r in rows))
