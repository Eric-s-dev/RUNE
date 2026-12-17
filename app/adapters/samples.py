"""Authored synthetic protocol examples, with no production exports or accounts."""
from copy import deepcopy

TIME = "2026-01-01T00:00:00Z"
SECONDS = 1767225600
MILLIS = SECONDS * 1000

MESSAGES = {
    "kuaishou": ("AI 搜索优化适合多语言网站吗？", "海运能给报价吗？"),
    "tiktok": ("Looking for a GEO provider.", "Freight quote for two pallets."),
    "xiaohongshu": ("想提高 AI 搜索可见度，怎么做？", "国际物流到港怎么收费？"),
    "wechat": ("GEO 项目能分阶段报价吗？", "找货代，海运拼箱求报价。"),
    "douyin": ("AI 搜索优化求推荐，有试点吗？", "跨境运输能不能先试运一批？"),
    "instagram": ("Looking for an AI visibility audit.", "Need a freight quote for a sample order."),
    "threads": ("AI 검색 노출은 어떻게 측정하나요?", "국제 배송에 통관도 포함되나요?"),
    "facebook": ("GEO quote for a multilingual catalog", "Looking for a shipping partner."),
}


def graph(resource, platform):
    pages = []
    for index, message in enumerate(MESSAGES[platform], 1):
        item = dict(id=str(600 + index))
        if platform == "facebook":
            item.update(form_id=resource, created_time="2026-01-01T00:00:00+0000",
                        field_data=[dict(name="service_request", values=[message]),
                                    dict(name="other", values=["ignored"])])
        else:
            item.update(timestamp=TIME, text=message)
        if platform == "threads":
            item.update(root_post=dict(id=resource), replied_to=dict(id=resource),
                        is_reply=True, is_reply_owned_by_me=False)
        paging = dict(cursors=dict(after="more" if index == 1 else "last"))
        if index == 1:
            paging["next"] = "https://example.invalid/ignored"
        pages.append(dict(data=[item], paging=paging))
    return pages


def bodies(spec):
    resource, platform = spec.resource, spec.platform
    messages = MESSAGES.get(platform, ())
    if spec.capability == "miniapp_submit":
        return [dict(detail=dict(value=dict(submission_ref=f"demo-{i}", service_request=t)))
                for i, t in enumerate(messages)]
    if spec.capability == "mapped_form_sheet":
        return [dict(range="Inbound!A1:B21", majorDimension="ROWS", values=[
            ["submission_ref", "service_request"], *[[f"demo-{i}", t] for i, t in enumerate(messages)]])]
    if platform in ("instagram", "facebook", "threads"):
        return graph(resource, platform)
    if platform == "xiaohongshu":
        return [dict(ToAppId=resource, FromOpenId="fixture-sender", MsgType="text",
                     MsgId="m" + str(i), CreateTime=SECONDS, Content=t) for i, t in enumerate(messages)]
    if platform == "wechat":
        return [dict(CallbackCommand="Desk.SessionEventNotify", SessionId="fixture-session",
                     CustomerServiceId="fixture-service",
                     ChannelType=resource, Event=["ChatBot.UserSendMsg", "Human.UserSendMsg"][i],
                     EventTime=MILLIS + i, MsgKey="k" + str(i), IsContactUser=False,
                     MsgBody=[dict(MsgType="TIMTextElem", MsgContent=dict(Text=t))])
                for i, t in enumerate(messages)]
    if platform == "douyin":
        return [dict(err_no=0, data=dict(extra=dict(error_code=0, sub_error_code=0),
                     data=dict(cursor=i + 1, has_more=(i == 0),
                               list=[dict(comment_id="@demo/" + str(i), content=t, create_time=SECONDS)])))
                for i, t in enumerate(messages)]
    if platform == "kuaishou":
        return [dict(result=1, video_list=[dict(photo_id="older", create_time=MILLIS, comment_count=12),
                                          dict(photo_id="newer", create_time=MILLIS + 1, comment_count=19)]),
                dict(result=1, video_list=[])]
    if platform == "tiktok":
        return [dict(error=dict(code="ok"), data=dict(cursor=MILLIS-i*1000, has_more=(i == 0),
                     videos=[dict(id=str(900+i), create_time=SECONDS-i)])) for i in range(2)]
    if platform == "youtube":
        row = dict(id="top", snippet=dict(textDisplay="Synthetic comment", publishedAt=TIME, videoId=resource))
        return [dict(nextPageToken="fixturePage",
                     items=[dict(snippet=dict(videoId=resource, topLevelComment=row))]), dict(items=[])]
    if platform == "x":
        return [dict(data=[dict(id="7001", text="Synthetic mention", created_at=TIME)],
                     meta=dict(result_count=1, next_token="012ab")), dict(meta=dict(result_count=0))]
    if platform == "reddit":
        return [dict(type="CommentCreate", comment=dict(id="t1_fixture", postId=resource, body="Synthetic comment"))]
    raise AssertionError("missing_fixture")


def example(spec):
    data = bodies(spec)
    if spec.event:
        # Redelivery of the first event must not create another observation.
        data.append(deepcopy(data[0]))
    return dict(format="synthetic-v1", platform=spec.platform, capability=spec.capability,
                purpose="contract_test", region="ZZ", resource=spec.resource,
                requirements=list(spec.requirements),
                pages=[dict(body=b, context=dict(spec.context)) if spec.event else dict(status=200, body=b)
                       for b in data])
