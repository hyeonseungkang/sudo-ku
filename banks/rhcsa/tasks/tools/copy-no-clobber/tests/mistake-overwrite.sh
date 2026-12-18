#!/usr/bin/env bash
# Common mistake: plain cp overwrites the locally changed file.
cp "/srv/$P_WORD-new/"*.conf "/srv/$P_WORD-live/"
