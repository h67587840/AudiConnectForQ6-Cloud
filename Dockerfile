FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY Directory.Build.props VERSION.txt ./
COPY AudiConnect.Web/AudiConnect.Web.csproj AudiConnect.Web/
RUN dotnet restore AudiConnect.Web/AudiConnect.Web.csproj
COPY AudiConnect.Web/ AudiConnect.Web/
RUN dotnet publish AudiConnect.Web/AudiConnect.Web.csproj -c Release -o /app --no-restore
FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /app .
COPY LICENSE THIRD_PARTY_NOTICES.md /app/
COPY LICENSES/ /app/LICENSES/
ENV Audi__DataDirectory=/data
USER app
ENTRYPOINT ["dotnet","AudiConnect.Web.dll"]
