"""Vistas públicas de historias y reseñas."""

from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render

from .models import Review, Story

STORIES_PER_PAGE = 9
REVIEWS_PER_PAGE = 12


def story_list(request):
    stories = Story.objects.filter(is_published=True)
    page = Paginator(stories, STORIES_PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "sitecontent/story_list.html", {"page": page})


def story_detail(request, slug):
    story = get_object_or_404(Story.objects.filter(is_published=True), slug=slug)
    related_stories = Story.objects.filter(is_published=True).exclude(pk=story.pk)[:3]
    return render(
        request,
        "sitecontent/story_detail.html",
        {"story": story, "related_stories": related_stories},
    )


def review_list(request):
    reviews = Review.objects.filter(is_published=True).select_related("product")
    page = Paginator(reviews, REVIEWS_PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "sitecontent/review_list.html", {"page": page})
